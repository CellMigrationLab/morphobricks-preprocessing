"""The hash of a feature's definition, which recorded hashes depend on."""

from __future__ import annotations

import hashlib
import json
from enum import Enum

import pytest

from morphobricks_preprocessing import definition_sha256


class Kind(Enum):
    """A plain enum, which JSON cannot write by itself."""

    LENGTH = "length"


def test_a_definition_is_hashed_as_canonical_json():
    content = {"key": "area", "cases": ("é", Kind.LENGTH), "n": None, "deep": [("a", 1.5)]}
    text = '{"cases":["é","length"],"deep":[["a",1.5]],"key":"area","n":null}'
    assert definition_sha256(content) == hashlib.sha256(text.encode()).hexdigest()
    assert definition_sha256(json.loads(text)) == definition_sha256(content)
    with pytest.raises(TypeError, match="cannot hold a set"):
        definition_sha256({"key": {1}})
