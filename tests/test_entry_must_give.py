"""Settings that must be given although they have a default (Spec ADR 0007 A16)."""

from __future__ import annotations

import pytest

from morphobricks_preprocessing import entry_errors as errors
from morphobricks_preprocessing.entry_settings import (
    DeclarationError,
    read_declaration,
    resolve_settings,
    settings_template,
)
from test_entry_settings import DECLARED, _declaration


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
