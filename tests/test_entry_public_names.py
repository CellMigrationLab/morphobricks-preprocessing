"""The entry kit's public names are the contract's (§21.6) and give what the bricks' copies gave.

MorphoCoverage, MorphoEmbed and MorphoObjects still hold copies of some of these (topology study
of 21 December 2026, finding F8). They can delete them only when the public name gives the same
result, so the expected values here are written out, not computed by the code under test.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

import morphobricks_preprocessing as package
from morphobricks_preprocessing import (
    ENTRY_FILENAME,
    InvalidSetting,
    MissingSetting,
    cross_brick_names,
    entry_setting_invalid,
    entry_setting_missing,
    file_sha256,
    output_files,
)

CONTRACT = Path(__file__).parents[1] / "docs" / "advanced" / "contract.md"


def _section() -> str:
    text = CONTRACT.read_text(encoding="utf-8")
    return text.split("**21.6 The entry's public names.**")[1].split("\n## ")[0]


def test_the_contract_names_every_public_entry_name_and_no_other():
    named = {n for n in re.findall(r"`([A-Za-z_0-9]+)", _section()) if hasattr(package, n)}
    assert "EntryRecordError" in named and named == {*cross_brick_names.__all__, "file_sha256"}
    assert named <= set(package.__all__)


@pytest.mark.parametrize("size", [0, 1, 2**20 - 1, 2**20, 2**20 + 1, 3 * 2**20 + 7])
def test_file_sha256_is_the_digest_of_the_whole_file(tmp_path, size):
    """The digest of MorphoObjects' whole read and MorphoEmbed's 1 MiB blocks, at every edge."""
    data = (bytes(range(251)) * (size // 251 + 1))[:size]
    path = tmp_path / "file.bin"
    path.write_bytes(data)
    assert file_sha256(path) == file_sha256(str(path)) == hashlib.sha256(data).hexdigest()


def test_output_files_lists_every_file_but_the_record(tmp_path):
    (tmp_path / "b").mkdir()
    for name in ("z.csv", "b/a.csv", ENTRY_FILENAME):
        (tmp_path / name).write_bytes(name.encode())
    expected = {n: hashlib.sha256(n.encode()).hexdigest() for n in ("b/a.csv", "z.csv")}
    assert output_files(tmp_path) == expected
    assert list(output_files(tmp_path)) == ["b/a.csv", "z.csv"]


def test_the_setting_refusals_are_word_for_word_the_texts_the_bricks_copied():
    missing = entry_setting_missing(
        "morphocoverage", [MissingSetting("entry.design", ("paired", "unpaired"))]
    )
    assert str(missing) == (
        "ENTRY_SETTING_MISSING: morphocoverage needs 1 setting(s) that have no default: "
        "entry.design (paired | unpaired). Give each once (settings=, --settings FILE, or --set "
        "<section>.<key>=<value>; morphocoverage settings -o FILE --run-folder RUN writes one to "
        "fill). Nothing was read or written."
    )
    invalid = entry_setting_invalid([InvalidSetting("a.b", "it is 3", "Give 2.")])
    assert str(invalid) == "ENTRY_SETTING_INVALID: a.b: it is 3. Give 2."
    assert (invalid.fix, invalid.subjects) == ("Give 2.", ("a.b",))
