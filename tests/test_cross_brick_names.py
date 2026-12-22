"""The names the other bricks import from preprocessing are in its ``__all__`` (roadmap GR1).

The GR1 survey (Spec ``tools/public_imports.py``) found these names imported by the other bricks'
source from the submodules that define them while the package did not declare them public.
They are now exported from the package and listed in ``__all__``; the submodule routes stay.
"""

from __future__ import annotations

import importlib

import pytest

import morphobricks_preprocessing as package

CROSS_BRICK = {
    "entry_errors": (
        "InvalidSetting",
        "MissingSetting",
        "entry_setting_invalid",
        "entry_setting_missing",
    ),
    "entry_record": (
        "entry_error_json",
        "output_files",
        "recorded_settings",
        "resolver_part",
        "run_folder_part",
        "source_part",
    ),
    "entry_settings": ("PLACEHOLDER",),
    "run_inputs_request": ("BINARY_MASK_POLICIES",),
}


@pytest.mark.parametrize(
    ("module", "name"), [(m, n) for m, names in CROSS_BRICK.items() for n in names]
)
def test_the_name_is_declared_public_and_is_the_submodules(module, name):
    assert name in package.__all__
    assert getattr(package, name) is getattr(
        importlib.import_module(f"morphobricks_preprocessing.{module}"), name
    )


def test_the_package_lists_each_name_once():
    assert len(package.__all__) == len(set(package.__all__))
