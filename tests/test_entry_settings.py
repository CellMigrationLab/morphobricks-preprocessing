"""The ENTRY_* constructors and the entry settings reader (Spec ADR 0007 RE5, RE6, R2; E4, E5)."""

from __future__ import annotations

import pickle
import tomllib
from pathlib import Path

import pytest

from morphobricks_preprocessing import RunInputs
from morphobricks_preprocessing import entry_errors as errors
from morphobricks_preprocessing.entry_record import build_record
from morphobricks_preprocessing.entry_settings import (
    BRICK_DEFAULTS,
    SPEC_DEFAULTS,
    DeclarationError,
    EntryDeviceWarning,
    folder_values,
    read_declaration,
    resolve_settings,
    settings_template,
)
from morphobricks_preprocessing.testing import make_described_run
from spec_pin import fixtures

VALID = {item.name.split("_")[0]: item for item in fixtures("valid")}
CITED = SPEC_DEFAULTS["keep_border_objects"].citation

DEFAULTS = {
    "settings_version": 1,
    "common": {
        "patch_size": {"default": 128, "unit": "px", "help": "Patch side."},
        "channels": {"unit": "", "help": "The channels to read."},
        "keep_border_objects": {"default": False, "unit": "", "help": "Keep border objects."},
        "workers": {"default": 1, "unit": "1", "help": "Threads."},
        "channel_index": {"unit": "", "help": "Never a setting."},
        "time_point": {"unit": "", "help": "The time point."},
    },
    "grid": {"overlap": {"default": 0.0, "unit": "1", "help": "Overlap."}},
}
DECLARED = {
    "common.patch_size": {"type": "integer"},
    "common.channels": {"type": "list[string]", "allowed": {"from_folder": "channel_ids"}},
    "common.keep_border_objects": {"type": "boolean", "default": False, "spec": CITED},
    "common.workers": {"type": "integer", "affects_values": False},
    "common.channel_index": {"type": "integer", "recorded_fact": "the resolver's C index"},
    "common.time_point": {"type": "integer", "allowed": {"from_folder": "time_points"}},
    "grid.overlap": {"type": "number", "required": "never"},
}


def _declaration(**changes):
    return read_declaration("demo", DEFAULTS, {**DECLARED, **changes})


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    run = make_described_run(tmp_path_factory.mktemp("v01"), VALID["v01"].data)
    return RunInputs.open(run.output)


def test_a_run_given_nothing_is_missing_every_required_setting_without_a_default():
    with pytest.raises(errors.EntryError) as raised:
        resolve_settings(_declaration())
    refusal = raised.value
    assert refusal.code == "ENTRY_SETTING_MISSING"
    # patch_size has a defaults.toml default and is not asked (ADR 0007 RE5, 26 December 2026).
    assert refusal.subjects == ("common.channels", "common.time_point")
    assert str(refusal).startswith("ENTRY_SETTING_MISSING: demo needs 2 setting(s)")
    assert "demo settings -o FILE --run-folder RUN" in refusal.fix


def test_given_values_spec_defaults_and_fixed_values_have_their_sources(inputs):
    given = {"common": {"patch_size": 128, "channels": ["DNA"], "workers": 2}}
    found = resolve_settings(_declaration(), given, inputs=inputs)
    assert found.sources == {
        "common.patch_size": "given",
        "common.channels": "given",
        "common.workers": "given",
        "common.keep_border_objects": "spec_default",
        "common.time_point": "fixed",  # one time point on this folder
        "grid.overlap": "brick_default",
    }
    unset = resolve_settings(
        _declaration(), {"common": {"patch_size": 1, "channels": ["DNA"]}}, inputs=inputs
    )
    assert unset.sources["common.workers"] == "execution_default"  # RE7, never in the identity
    record = found.record()
    assert record["common.patch_size"]["equals_default"] is True
    assert record["common.keep_border_objects"] == {
        "value": False,
        "source": "spec_default",
        "spec": CITED,
        "affects_values": True,
    }
    assert "common.workers" not in found.identity()  # an execution setting (RE7)
    assert found.as_settings()["common"]["patch_size"] == 128


def test_only_a_required_setting_with_one_allowed_value_is_fixed(inputs):
    """One allowed value on this folder fixes a setting that would be asked, never an optional
    one: an optional mask or time point must not be switched on because the folder has only one
    (owner, 2 December 2026; found by fiberfeatures on Spec fixture v28). A setting required
    `when` another value holds is fixed only once it is required."""
    defaults = {
        **DEFAULTS,
        "common": {
            **DEFAULTS["common"],
            "mode": {"unit": "", "help": "The mode."},
            "region_time": {"unit": "", "help": "An optional time point."},
            "mode_time": {"unit": "", "help": "A time point the patch mode needs."},
        },
    }
    declared = {
        **DECLARED,
        "common.mode": {"type": "string", "allowed": ["plain", "patch"]},
        "common.region_time": {
            "type": "integer",
            "allowed": {"from_folder": "time_points"},
            "required": "never",
        },
        "common.mode_time": {
            "type": "integer",
            "allowed": {"from_folder": "time_points"},
            "required": {"when": {"setting": "common.mode", "equals": "patch"}},
        },
    }
    declaration = read_declaration("demo", defaults, declared)
    base = {"patch_size": 128, "channels": ["DNA"]}
    plain = resolve_settings(declaration, {"common": {**base, "mode": "plain"}}, inputs=inputs)
    assert plain.sources["common.time_point"] == "fixed"  # required: still fixed
    assert "common.region_time" not in plain.sources  # optional: never switched on
    assert "common.mode_time" not in plain.sources  # not required in this mode
    patch = resolve_settings(declaration, {"common": {**base, "mode": "patch"}}, inputs=inputs)
    assert patch.sources["common.mode_time"] == "fixed"
    assert "common.region_time" not in patch.sources
    template = tomllib.loads(settings_template(declaration, inputs).replace("<CHOOSE", "CHOOSE"))
    assert "region_time" not in template["common"]
    assert template["common"]["time_point"] == 0


def test_every_problem_is_listed_in_one_invalid_refusal(inputs):
    given = {
        "common": {"patch_size": "big", "channels": ["GFP"], "channel_index": 0},
        "grid": {"overlap": 0.5},
    }
    with pytest.raises(errors.EntryError) as raised:
        resolve_settings(_declaration(), given, inputs=inputs)
    refusal = raised.value
    assert refusal.code == "ENTRY_SETTING_INVALID"
    assert refusal.subjects == ("common.channel_index", "common.channels", "common.patch_size")
    lines = str(refusal).splitlines()
    assert all(line.startswith("ENTRY_SETTING_INVALID: common.") for line in lines)
    assert "is read from the run folder (the resolver's C index); it is not a setting" in lines[0]


def test_an_unknown_key_and_a_structure_refusal_are_invalid(tmp_path):
    with pytest.raises(
        errors.EntryError, match="patch_sise: not a setting.*use one of: .*common.patch_size"
    ):
        resolve_settings(_declaration(), {"common": {"patch_sise": 1}})
    with pytest.raises(errors.EntryError, match="no section|unknown|section"):
        resolve_settings(_declaration(), {"nowhere": {"x": 1}})
    bad = tmp_path / "s.toml"
    bad.write_text("[common\n", encoding="utf-8")
    with pytest.raises(
        errors.EntryError, match="ENTRY_SETTING_INVALID: settings: .*cannot be read"
    ):
        resolve_settings(_declaration(), bad)


def test_all_is_a_channel_list_value_and_a_placeholder_is_missing(inputs):
    given = {"common": {"patch_size": 64, "channels": "<CHOOSE: DNA | ACTIN | all>"}}
    with pytest.raises(errors.EntryError) as raised:
        resolve_settings(_declaration(), given, inputs=inputs)
    assert raised.value.subjects == ("common.channels",)
    assert "common.channels (DNA | ACTIN | all)" in str(raised.value)
    given["common"]["channels"] = "all"  # a list[string] setting, still "all" (ADR 0007)
    found = resolve_settings(_declaration(), given, inputs=inputs)
    assert (found.values["common.channels"], found.sources["common.channels"]) == ("all", "given")
    unopened = resolve_settings(
        _declaration(), {**given, "common": {**given["common"], "time_point": 0}}
    )
    assert unopened.values["common.channels"] == "all"  # the type check does not refuse it either
    given["common"]["channels"] = "ALL"
    with pytest.raises(errors.EntryError, match="not of type list"):
        resolve_settings(_declaration(), given, inputs=inputs)


def test_a_short_and_a_full_file_have_one_identity_and_the_short_one_says_its_defaults(inputs):
    short = resolve_settings(_declaration(), {"common": {"channels": ["DNA"]}}, inputs=inputs)
    text = settings_template(_declaration(), inputs).replace("<CHOOSE: DNA | ACTIN>", "DNA")
    full = resolve_settings(_declaration(), tomllib.loads(text), inputs=inputs)
    assert dict(short.values) == dict(full.values)
    assert short.identity() == full.identity()
    assert short.sources["common.patch_size"] == "brick_default"
    assert short.sources["common.workers"] == "execution_default"
    assert set(full.sources.values()) == {"given"}
    assert short.record()["common.patch_size"] == {
        "value": 128,
        "source": "brick_default",
        "affects_values": True,
    }


def test_a_placeholder_is_asked_and_a_default_the_folder_does_not_allow_is_not_used(inputs):
    given = {"common": {"channels": ["DNA"], "patch_size": "<CHOOSE: a side>"}}
    with pytest.raises(errors.EntryError) as raised:
        resolve_settings(_declaration(), given, inputs=inputs)
    assert raised.value.subjects == ("common.patch_size",)
    defaults = {"settings_version": 1, "common": {"c": {"default": "GFP", "unit": "", "help": "C"}}}
    from_folder = {"type": "string", "allowed": {"from_folder": "channel_ids"}}
    declaration = read_declaration("demo", defaults, {"common.c": from_folder})
    with pytest.raises(errors.EntryError) as raised:
        resolve_settings(declaration, inputs=inputs)
    assert raised.value.code == "ENTRY_SETTING_MISSING"
    assert "common.c (DNA | ACTIN" in str(raised.value)


def test_a_default_can_make_another_setting_asked_and_is_never_shared(inputs):
    """The default counts for `when`, and a run cannot change the declaration through its value."""
    defaults = {
        "settings_version": 1,
        "common": {
            "mode": {"default": "patch", "unit": "", "help": "Mode."},
            "side": {"unit": "px", "help": "Side."},
            "table": {"default": {"a": 1}, "unit": "", "help": "A table."},
        },
    }
    when = {"when": {"setting": "common.mode", "equals": "patch"}}
    declared = {
        "common.mode": {"type": "string", "allowed": ["patch", "plain"]},
        "common.side": {"type": "integer", "required": when},
        "common.table": {"type": "table"},
    }
    declaration = read_declaration("demo", defaults, declared)
    with pytest.raises(errors.EntryError) as raised:
        resolve_settings(declaration, inputs=inputs)
    assert raised.value.subjects == ("common.side",)
    found = resolve_settings(declaration, {"common": {"mode": "plain"}}, inputs=inputs)
    found.values["common.table"]["a"] = 2
    assert declaration.settings["common.table"].brick_default == {"a": 1}


def _must_give(required="always", **changes):
    """Return a declaration whose ``common.scale`` must be given when ``required`` holds."""
    defaults = {
        "settings_version": 1,
        "common": {
            "features": {"unit": "", "help": "The features."},
            "scale": {"default": 0.5, "unit": "um", "help": "The scale."},
        },
    }
    declared = {
        "common.features": {"type": "list[string]", "required": "never"},
        "common.scale": {"type": "number", "required": required, "must_give": True, **changes},
    }
    return read_declaration("demo", defaults, declared)


def test_a_setting_that_must_be_given_is_asked_with_its_default_as_the_usual_value():
    for given in (None, {"common": {"scale": "<CHOOSE: a scale>"}}):
        with pytest.raises(errors.EntryError) as raised:
            resolve_settings(_must_give(), given)
        assert raised.value.code == "ENTRY_SETTING_MISSING"
        assert raised.value.subjects == ("common.scale",)
        assert "common.scale (The scale; usual value: 0.5 um)" in str(raised.value)
    found = resolve_settings(_must_give(), {"common": {"scale": 0.5}})
    assert found.sources["common.scale"] == "given"
    assert "scale = 0.5" in settings_template(_must_give())  # written out, to keep or change
    recorded = resolve_settings(_must_give(), recorded={"common.scale": 2.0})
    assert (recorded.values["common.scale"], recorded.sources["common.scale"]) == (2.0, "record")


def test_a_setting_that_must_be_given_takes_its_default_where_the_run_does_not_need_it():
    declaration = _must_give({"when": {"setting": "common.features", "contains": "wide"}})
    for features in ({}, {"features": ["mean"]}):
        short = resolve_settings(declaration, {"common": features})
        assert short.sources["common.scale"] == "brick_default"
        full = resolve_settings(declaration, {"common": {**features, "scale": 0.5}})
        assert short.identity() == full.identity()
    with pytest.raises(errors.EntryError) as raised:
        resolve_settings(declaration, {"common": {"features": ["mean", "wide"]}})
    assert raised.value.subjects == ("common.scale",)


@pytest.mark.parametrize(
    ("key", "changes"),
    [
        ("common.channels", {"must_give": True}),  # no default to suggest
        ("common.keep_border_objects", {"must_give": True}),  # the Spec's default
        ("common.patch_size", {"must_give": "yes"}),
    ],
)
def test_a_wrong_must_give_mark_is_a_declaration_error(key, changes):
    with pytest.raises(DeclarationError, match="must_give"):
        _declaration(**{key: {**DECLARED[key], **changes}})


def test_the_notebooks_device_goes_before_the_bricks():
    defaults = {
        "settings_version": 1,
        "common": {"device": {"default": "cpu", "unit": "", "help": "Device."}},
    }
    declared = {"common.device": {"type": "string", "allowed": ["cpu", "cuda"]}}
    declaration = read_declaration("demo", defaults, declared)
    assert resolve_settings(declaration).sources["common.device"] == "brick_default"
    found = resolve_settings(declaration, notebook_device="cuda")
    assert (found.values["common.device"], found.sources["common.device"]) == (
        "cuda",
        "notebook_default",
    )


def test_an_earlier_record_fills_a_setting_with_source_record(inputs):
    found = resolve_settings(
        _declaration(),
        {"common": {"channels": ["ACTIN"]}},
        inputs=inputs,
        recorded={"common.patch_size": 32},
    )
    assert (found.values["common.patch_size"], found.sources["common.patch_size"]) == (
        32,
        "record",
    )


def test_the_template_lists_the_folders_values_and_reads_back(inputs, tmp_path):
    text = settings_template(_declaration(), inputs)
    data = tomllib.loads(text)
    assert data["common"]["channels"] == ["<CHOOSE: DNA | ACTIN>"]
    assert 'channels = ["<CHOOSE: DNA | ACTIN>"]  # or, without the brackets: "all"' in text
    assert data["common"]["patch_size"] == 128  # defaults written out, seen by the person
    assert f"keep_border_objects = false  # Spec default: {CITED}" in text
    assert "channel_index" not in data["common"]  # a recorded fact is never asked
    path = tmp_path / "settings.toml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(errors.EntryError, match="ENTRY_SETTING_MISSING"):
        resolve_settings(_declaration(), path, inputs=inputs)
    path.write_text(text.replace('"<CHOOSE: DNA | ACTIN>"', '"DNA"'), encoding="utf-8")
    found = resolve_settings(_declaration(), path, inputs=inputs)
    assert found.sources["common.patch_size"] == "given"


KINDS = {  # name -> (declaration, the TOML a person writes for each offered word)
    "text": ({"type": "string", "allowed": ["a", "b"]}, ['"a"', '"b"']),
    "integer": ({"type": "integer", "allowed": [2, 3]}, ["2", "3"]),
    "number": ({"type": "number", "allowed": [0.5, 2]}, ["0.5", "2"]),
    "boolean": ({"type": "boolean", "allowed": [True, False]}, ["true", "false"]),
    "texts": ({"type": "list[string]", "allowed": ["a", "b"]}, ['"a"', '"b"', '"a", "b"']),
    "integers": ({"type": "list[integer]", "allowed": [2, 3]}, ["2", "3", "2, 3"]),
    "numbers": ({"type": "list[number]", "allowed": [0.5, 2]}, ["0.5", "2"]),
    "items": ({"type": "list", "allowed": ["a", "b"]}, ['"a"', '"b"']),
    "channels": (
        {"type": "list[string]", "allowed": {"from_folder": "channel_ids"}},
        ['"DNA"', '"ACTIN"', '"DNA", "ACTIN"'],
    ),
}


def _one(kind):
    """Return the declaration of one setting of ``kind`` that has no default."""
    defaults = {"settings_version": 1, "common": {kind: {"unit": "", "help": "Choose."}}}
    return read_declaration("demo", defaults, {f"common.{kind}": KINDS[kind][0]})


@pytest.mark.parametrize("kind", KINDS)
def test_every_offered_word_filled_into_the_template_is_accepted(kind, inputs, tmp_path):
    declaration = _one(kind)
    text = settings_template(declaration, inputs)
    offered = tomllib.loads(text)["common"][kind]
    listed = KINDS[kind][0]["type"].startswith("list")
    assert isinstance(offered, list) is listed
    placeholder = offered[0] if listed else offered
    words = KINDS[kind][1]
    assert placeholder[len("<CHOOSE: ") : -1].split(" | ") == [
        word.strip('"') for word in words if ", " not in word
    ]
    path = tmp_path / "settings.toml"
    for word in words:
        path.write_text(text.replace(f'"{placeholder}"', word), encoding="utf-8")
        found = resolve_settings(declaration, path, inputs=inputs)
        assert found.sources[f"common.{kind}"] == "given"
    if kind == "channels":  # the comment's "all", in place of the whole list
        path.write_text(text.replace(f'["{placeholder}"]', '"all"'), encoding="utf-8")
        assert resolve_settings(declaration, path, inputs=inputs).values["common.channels"] == "all"


@pytest.mark.parametrize("kind", ["texts", "integers", "items", "channels"])
def test_a_placeholder_left_in_a_list_is_refused_as_missing(kind, inputs, tmp_path):
    declaration = _one(kind)
    path = tmp_path / "settings.toml"
    path.write_text(settings_template(declaration, inputs), encoding="utf-8")
    with pytest.raises(errors.EntryError) as raised:
        resolve_settings(declaration, path, inputs=inputs)
    assert raised.value.code == "ENTRY_SETTING_MISSING"
    assert raised.value.subjects == (f"common.{kind}",)


def test_a_placeholder_beside_other_values_in_a_list_is_invalid():
    """With no allowed values nothing else would refuse the placeholder."""
    declaration = read_declaration(
        "demo",
        {"settings_version": 1, "common": {"names": {"unit": "", "help": "Names."}}},
        {"common.names": {"type": "list[string]"}},
    )
    assert tomllib.loads(settings_template(declaration))["common"]["names"] == ["<CHOOSE: Names.>"]
    with pytest.raises(errors.EntryError, match="beside other values"):
        resolve_settings(declaration, {"common": {"names": ["a", "<CHOOSE: Names.>"]}})


def test_folder_values_read_no_pixel(inputs):
    assert folder_values(inputs, "channel_ids") == ("DNA", "ACTIN")
    assert folder_values(inputs, "time_points") == (0,)
    assert folder_values(inputs, "rgb_units") == ()
    assert folder_values(inputs, "mask_ids") == ()
    assert folder_values(inputs, "fov_keys")[0] == list(inputs.fovs()[0].key)


def test_a_default_off_the_closed_list_is_a_declaration_error():
    with pytest.raises(DeclarationError, match="closed list"):
        _declaration(**{"common.patch_size": {"type": "integer", "default": 128, "spec": "x"}})
    with pytest.raises(DeclarationError, match="closed list"):
        _declaration(
            **{"common.keep_border_objects": {"type": "boolean", "default": True, "spec": CITED}}
        )
    with pytest.raises(DeclarationError, match="different settings"):
        read_declaration("demo", DEFAULTS, {k: v for k, v in DECLARED.items() if "grid" not in k})
    closed = {
        "common.fov_subset": {"type": "fov_subset", "default": "all", "spec": "ADR 0002 AR12"}
    }
    assert "common.fov_subset" in _declaration(**closed).settings  # closed-list keys alone


def test_the_closed_list_is_the_adrs():
    assert {name: (row.type, row.value) for name, row in SPEC_DEFAULTS.items()} == {
        "execution_route": ("string", "whole_plane"),
        "scoring_unit": ("string", "repeat_group"),
        "device": ("string", None),
        "fov_subset": ("fov_subset", "all"),
        "keep_border_objects": ("boolean", False),
        "inspection": ("string", "thumbnails"),
        "design": ("string", "paired"),
        "format": ("string", "parquet"),
    }


def test_the_closed_list_is_the_vendored_gates():
    # #664: a row the Spec adds to G11's list must reach SPEC_DEFAULTS; a notebook-only row's value
    # (the device's) holds only for its packages, in BRICK_DEFAULTS
    path = Path(__file__).resolve().parents[1] / "tools" / "gates" / "spec_defaults.toml"
    rows = tomllib.loads(path.read_text(encoding="utf-8"))["defaults"]
    shared = {n: None if "packages" in row else row.get("value") for n, row in rows.items()}
    assert {name: (rows[name]["type"], value) for name, value in shared.items()} == {
        name: (row.type, row.value) for name, row in SPEC_DEFAULTS.items()
    }
    assert {
        (package, name): row["value"]
        for name, row in rows.items()
        for package in row.get("packages", ())
    } == {key: row.value for key, row in BRICK_DEFAULTS.items()}


def test_the_device_is_the_notebooks_only_in_the_notebook():
    defaults = {"settings_version": 1, "common": {"device": {"unit": "", "help": "Device."}}}
    declared = {
        "common.device": {
            "type": "string",
            "allowed": ["cpu", "cuda"],
            "spec": SPEC_DEFAULTS["device"].citation,
            "default": None,
        }
    }
    declaration = read_declaration("demo", defaults, declared)
    with pytest.raises(errors.EntryError, match=r"common.device \(cpu \| cuda\)"):
        resolve_settings(declaration)
    found = resolve_settings(declaration, notebook_device="cuda")
    assert found.sources["common.device"] == "notebook_default"


CUDA = BRICK_DEFAULTS["fiberfeatures", "device"]
DEVICE = {"type": "string", "allowed": ["cpu", "cuda"], "default": "cuda", "spec": CUDA.citation}


def _with_device(brick="fiberfeatures", **changes):
    defaults = {"settings_version": 1, "common": {"device": {"unit": "", "help": "Device."}}}
    return read_declaration(brick, defaults, {"common.device": {**DEVICE, **changes}})


def test_only_fiberfeatures_has_a_default_device_and_it_is_cuda():
    """Owner decision of 15 December 2026 (Spec ADR 0002 AR9)."""
    assert list(BRICK_DEFAULTS) == [("fiberfeatures", "device")]
    assert _with_device().settings["common.device"].spec_default is CUDA
    for brick, changes in (
        ("morphoembed", {}),
        ("fiberfeatures", {"default": "cpu"}),
        ("fiberfeatures", {"default": None}),
        ("fiberfeatures", {"spec": SPEC_DEFAULTS["device"].citation}),
    ):
        with pytest.raises(DeclarationError, match="closed list"):
            _with_device(brick, **changes)


def _no_gpu(declaration, *args, **changes):
    """Resolve where the GPU cannot be used: the CPU replaces a default, with its warning."""
    asked = []
    with pytest.warns(EntryDeviceWarning, match="the CPU is used: no GPU here"):
        found = resolve_settings(
            declaration, *args, cuda_problem=lambda: asked.append(1) or "no GPU here", **changes
        )
    assert asked == [1]
    return found


def test_a_default_cuda_is_the_gpu_or_else_the_cpu_with_its_reason():
    used = resolve_settings(_with_device(), notebook_device="cpu", cuda_problem=lambda: None)
    assert (used.values["common.device"], used.device_default) == ("cuda", None)
    assert used.sources["common.device"] == "spec_default"  # not the notebook's device
    found = _no_gpu(_with_device())
    assert found.device_default == {"declared": "cuda", "reason": "no GPU here"}
    record = found.record()["common.device"]
    assert (record["value"], record["source"]) == ("cpu", "spec_default")
    named = resolve_settings(_with_device(), {"settings_version": 1, "common": {"device": "cpu"}})
    assert found.identity() == named.identity() != used.identity()  # the device used, alone
    with pytest.raises(ValueError, match="needs cuda_problem"):
        resolve_settings(_with_device())


@pytest.mark.parametrize("device", ["cpu", "cuda"])
@pytest.mark.parametrize("route", ["given", "record"])
def test_a_named_device_is_never_replaced(route, device):
    def asked():
        raise AssertionError("the GPU was asked for although a device was named")

    settings = {"settings_version": 1, "common": {"device": device}} if route == "given" else None
    recorded = {"common.device": device} if route == "record" else None
    found = resolve_settings(_with_device(), settings, recorded=recorded, cuda_problem=asked)
    assert (found.values["common.device"], found.sources["common.device"]) == (device, route)
    assert found.device_default is None


@pytest.mark.parametrize("allowed", [["cuda"], ["cpu"], None])
def test_a_default_cuda_needs_both_devices(allowed):
    with pytest.raises(DeclarationError, match="needs allowed"):
        _with_device(allowed=allowed)


@pytest.mark.parametrize(("device", "missing"), [("cuda", False), ("cpu", True)])
def test_a_setting_required_with_a_device_follows_the_device_used(device, missing):
    """The device is settled before the conditions on it are read."""
    defaults = {
        "settings_version": 1,
        "common": {
            "device": {"unit": "", "help": "Device."},
            "batch": {"unit": "", "help": "Batch."},
        },
    }
    when = {"when": {"setting": "common.device", "equals": device}}
    declared = {"common.device": DEVICE, "common.batch": {"type": "integer", "required": when}}
    declaration = read_declaration("fiberfeatures", defaults, declared)
    if missing:
        with (
            pytest.raises(errors.EntryError, match="common.batch"),
            pytest.warns(EntryDeviceWarning),
        ):
            resolve_settings(declaration, cuda_problem=lambda: "no GPU here")
    else:
        assert _no_gpu(declaration).values["common.device"] == "cpu"


def test_the_record_holds_the_replaced_default_whatever_the_brick_passes():
    parts = {
        "brick": {},
        "run_folder": {"plane_histograms": {}},
        "source": {},
        "resolver": {},
        "outputs": {},
    }
    replaced = build_record(**parts, settings=_no_gpu(_with_device()), execution={"threads": 1})
    assert replaced["execution"] == {
        "threads": 1,
        "device_default": {"declared": "cuda", "reason": "no GPU here"},
    }
    used = resolve_settings(_with_device(), cuda_problem=lambda: None)
    assert build_record(**parts, settings=used)["execution"] == {}
    named = resolve_settings(_with_device(), {"settings_version": 1, "common": {"device": "cpu"}})
    assert build_record(**parts, settings=named)["identity"] == replaced["identity"]


def test_a_settings_template_holds_a_default_device_as_a_comment(tmp_path):
    text = settings_template(_with_device())
    border = settings_template(_declaration())
    assert f"keep_border_objects = false  # Spec default: {CITED}" in border.splitlines()
    assert f'# device = "cuda"  # Spec default: {CUDA.citation}' in text.splitlines()
    path = tmp_path / "settings.toml"
    path.write_text(text, encoding="utf-8")
    found = _no_gpu(_with_device(), path)
    assert found.values["common.device"] == "cpu"  # nobody named it
    named = settings_template(_with_device(), given={"common.device": "cuda"})
    assert tomllib.loads(named)["common"]["device"] == "cuda"


def test_the_output_and_identity_refusals_have_their_texts_and_pickle():
    built = [
        errors.entry_output_place("/o", "the run folder", "/run"),
        errors.entry_output_exists("/o", "demo", ["settings.common.patch_size"]),
        errors.entry_output_incomplete("/o", "demo", "no record"),
        errors.entry_identity_uncertain("/o", "editable install", errors.UNCERTAIN_CODE, "demo"),
        errors.entry_identity_uncertain("/o", "record version 9", errors.UNCERTAIN_RECORD),
        errors.entry_identity_uncertain("/o", "moved", errors.UNCERTAIN_MOVED),
    ]
    for error in built:
        assert str(error).startswith(f"{error.code}: ") and str(error).endswith(error.fix)
        again = pickle.loads(pickle.dumps(error))
        assert again.as_json() == error.as_json()
    assert str(built[1]) == (
        "ENTRY_OUTPUT_EXISTS: /o already holds a demo output computed with other inputs: "
        "settings.common.patch_size. Give another --output, or remove that folder yourself; an "
        "output is never overwritten."
    )
    assert "Install a released demo" in str(built[3])
    tagged = built[1].with_subjects("cellpatcher")
    assert (str(tagged), tagged.subjects[-1]) == (str(built[1]), "cellpatcher")
    with pytest.raises(ValueError):
        errors.entry_identity_uncertain("/o", "x", "other")
    with pytest.raises(ValueError):
        errors.entry_setting_missing("demo", [])
