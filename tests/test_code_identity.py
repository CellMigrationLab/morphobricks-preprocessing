"""The verified code identity of a distribution (Spec ADR 0005 BM15; design §3, review w2 B1).

Small installations are written in ``tmp_path`` (a package, its ``.dist-info`` with ``METADATA``,
``RECORD`` and PEP 610 ``direct_url.json``), so every check (1)-(5) is driven on purpose: an
editable install, a missing ``RECORD``, a file whose hash differs, a ``.py`` file added but not in
``RECORD``, one listed without a hash, and a source tree earlier on ``sys.path``. Two builds of
one commit with different ``RECORD`` bytes are two identities. The installed normalization (a
non-editable VCS install) is checked for real.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import shutil
import subprocess
import sys
from importlib import metadata
from types import SimpleNamespace

import pytest

from code_identity_tree import COMMIT, FILES, install, modules_of
from morphobricks_preprocessing.code_identity import (
    code_identity,
    loaded_identity,
    replaced_since_loaded,
)
from morphobricks_preprocessing.lineage_schema import IDENTITY_KEYS, INSTALL_REPLACED


def test_a_verified_install_records_its_record_digest_and_commit(tmp_path):
    dist = install(tmp_path)
    found = code_identity(dist, modules_of(tmp_path))
    assert tuple(found) == IDENTITY_KEYS
    record = (tmp_path / "fakepkg-1.0.dist-info" / "RECORD").read_bytes()
    assert found == {
        "distribution": "fakepkg",
        "version": "1.0",
        "verified": True,
        "record_sha256": hashlib.sha256(record).hexdigest(),
        "vcs_commit": COMMIT,
        "reason": None,
    }


def test_an_editable_install_is_not_verified(tmp_path):
    found = code_identity(install(tmp_path, editable=True), modules_of(tmp_path))
    assert (found["verified"], found["reason"], found["vcs_commit"]) == (
        False,
        "editable install",
        None,
    )


def test_a_missing_record_is_not_verified(tmp_path):
    dist = install(tmp_path)
    (tmp_path / "fakepkg-1.0.dist-info" / "RECORD").unlink()
    found = code_identity(dist, modules_of(tmp_path))
    assert (found["verified"], found["reason"], found["record_sha256"]) == (
        False,
        "RECORD missing",
        None,
    )


def test_a_file_whose_hash_differs_is_not_verified(tmp_path):
    dist = install(tmp_path)
    (tmp_path / "fakepkg" / "mod.py").write_bytes(b"Y = 3\n")
    found = code_identity(dist, modules_of(tmp_path))
    assert (found["verified"], found["reason"]) == (False, "hash differs: fakepkg/mod.py")
    assert found["record_sha256"] is not None  # recorded as found


def test_a_py_file_added_to_the_package_is_not_verified(tmp_path):
    dist = install(tmp_path)
    (tmp_path / "fakepkg" / "added.py").write_bytes(b"Z = 1\n")
    found = code_identity(dist, modules_of(tmp_path))
    assert (found["verified"], found["reason"]) == (False, "not in RECORD: fakepkg/added.py")


def test_an_extension_module_added_to_the_package_is_not_verified(tmp_path):
    dist = install(tmp_path)
    (tmp_path / "fakepkg" / "fast.so").write_bytes(b"\x7fELF")
    assert code_identity(dist, modules_of(tmp_path))["reason"] == "not in RECORD: fakepkg/fast.so"


def test_a_py_file_listed_without_a_hash_is_not_verified(tmp_path):
    dist = install(tmp_path, unhashed=("fakepkg/mod.py",))
    found = code_identity(dist, modules_of(tmp_path))
    assert (found["verified"], found["reason"]) == (False, "no hash in RECORD: fakepkg/mod.py")


def test_pycache_files_are_not_package_code(tmp_path):
    dist = install(tmp_path)
    (tmp_path / "fakepkg" / "__pycache__").mkdir()
    (tmp_path / "fakepkg" / "__pycache__" / "mod.cpython-313.py").write_bytes(b"")
    assert code_identity(dist, modules_of(tmp_path))["verified"]


def test_a_module_from_a_source_tree_earlier_on_the_path_is_not_verified(tmp_path, monkeypatch):
    dist = install(tmp_path / "site")
    tree = tmp_path / "tree"
    (tree / "fakepkg").mkdir(parents=True)
    (tree / "fakepkg" / "__init__.py").write_bytes(b"X = 1\n")
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    monkeypatch.syspath_prepend(str(tree))  # the source tree wins the import
    monkeypatch.delitem(sys.modules, "fakepkg", raising=False)
    importlib.invalidate_caches()
    imported = importlib.import_module("fakepkg")
    try:
        assert imported.__file__.startswith(str(tree))
        found = code_identity(dist)  # sys.modules, as the helper checks it
        assert (found["verified"], found["reason"]) == (
            False,
            "module not from this installation: fakepkg",
        )
    finally:
        sys.modules.pop("fakepkg", None)


def test_an_install_reached_through_a_pth_path_without_pep610_is_not_verified(tmp_path):
    # An editable install whose installer wrote no direct_url.json: RECORD lists only a .pth
    # file pointing at a source tree, so no import package is checked (review of #323).
    tree = tmp_path / "tree"
    (tree / "fakepkg").mkdir(parents=True)
    (tree / "fakepkg" / "__init__.py").write_bytes(b"X = 1\n")
    site = tmp_path / "site"
    dist = install(site, {"_fakepkg.pth": f"{tree}\n".encode()})
    (site / "fakepkg-1.0.dist-info" / "direct_url.json").unlink()
    record = site / "fakepkg-1.0.dist-info" / "RECORD"
    rows = [r for r in record.read_text().splitlines() if "direct_url" not in r]
    record.write_text("\n".join(rows) + "\n", encoding="utf-8")
    modules = {"fakepkg": SimpleNamespace(__file__=str(tree / "fakepkg" / "__init__.py"))}
    found = code_identity(dist, modules)
    assert (found["verified"], found["reason"], found["vcs_commit"]) == (
        False,
        "no import package in RECORD",
        None,
    )
    assert found["record_sha256"] == hashlib.sha256(record.read_bytes()).hexdigest()


def test_two_builds_of_one_commit_are_two_identities(tmp_path):
    first = code_identity(install(tmp_path / "a"), modules_of(tmp_path / "a"))
    rebuilt = {**FILES, "fakepkg/extra.py": b"W = 1\n"}
    second = code_identity(install(tmp_path / "b", rebuilt), modules_of(tmp_path / "b"))
    assert first["verified"] and second["verified"]
    assert first["vcs_commit"] == second["vcs_commit"] == COMMIT
    assert first["record_sha256"] != second["record_sha256"]
    assert first != second


def test_the_installed_normalization_is_identified_for_real():
    dist = metadata.distribution("morphobricks-normalization")
    direct = json.loads(dist.read_text("direct_url.json") or "{}")
    if direct.get("dir_info", {}).get("editable"):
        pytest.skip("normalization is an editable install here: it is never verified")
    import morphobricks_normalization.stain  # noqa: F401  (imported, as by the helper)

    found = code_identity("morphobricks-normalization")
    record = (dist._path / "RECORD").read_bytes()
    assert found["record_sha256"] == hashlib.sha256(record).hexdigest()
    assert found["vcs_commit"] == direct.get("vcs_info", {}).get("commit_id")
    assert found["verified"], found["reason"]


def test_the_installed_preprocessing_is_identified_for_real():
    # Runs where the package is installed from a wheel (CI job wheel-identity); a development
    # checkout (pip install -e) is never verified.
    dist = metadata.distribution("morphobricks-preprocessing")
    direct = json.loads(dist.read_text("direct_url.json") or "{}")
    if direct.get("dir_info", {}).get("editable"):
        pytest.skip("preprocessing is an editable install here: it is never verified")
    import morphobricks_preprocessing.he_tissue_mask  # noqa: F401  (imported, as by the helper)

    found = code_identity("morphobricks-preprocessing")
    record = (dist._path / "RECORD").read_bytes()
    assert found["record_sha256"] == hashlib.sha256(record).hexdigest()
    assert found["verified"], found["reason"]


def _replace(site, value):
    """Replace the installation in place, as ``pip install`` in an open notebook does."""
    shutil.rmtree(site)
    return install(site, {**FILES, "fakepkg/mod.py": f"Y = {value}\n".encode()})


def test_a_package_replaced_while_its_old_code_is_loaded_is_not_verified(tmp_path):
    """Every file agrees with the new RECORD, yet the functions loaded are the old ones (#539)."""
    site = tmp_path / "site"
    dist = install(site)
    modules = modules_of(site)
    before = code_identity(dist, modules)
    assert before["verified"]
    after = code_identity(_replace(site, 222), modules)
    assert (after["verified"], after["reason"]) == (False, INSTALL_REPLACED)
    assert after["record_sha256"] != before["record_sha256"]
    again = code_identity(_replace(site, 2), modules)  # the build that was loaded, once more
    assert again == before


def test_an_identity_already_checked_is_not_returned_for_a_replaced_package(tmp_path, monkeypatch):
    site = tmp_path / "site"
    install(site)
    monkeypatch.syspath_prepend(str(site))
    assert loaded_identity("fakepkg")["verified"] and loaded_identity("fakepkg")["verified"]
    _replace(site, 222)
    assert loaded_identity("fakepkg")["reason"] == INSTALL_REPLACED


def test_an_upgrade_beside_the_loaded_code_is_a_replacement(tmp_path):
    """An upgrade writes another ``.dist-info`` folder where the earlier one was."""
    dist = install(tmp_path)
    assert not replaced_since_loaded(dist)
    folder = tmp_path / "fakepkg-1.0.dist-info"
    record = folder / "RECORD"
    record.write_text(record.read_text().replace("-1.0.", "-1.1."), encoding="utf-8")
    newer = folder.rename(tmp_path / "fakepkg-1.1.dist-info")
    assert replaced_since_loaded(metadata.PathDistribution(newer))


def test_the_packages_loaded_with_preprocessing_are_noted_at_import():
    """In a new interpreter: noted before any identity is asked for."""
    said = subprocess.run(
        [
            sys.executable,
            "-c",
            "import morphobricks_preprocessing.code_identity as c; "
            "print([p.name for p in c._LOADED])",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "morphobricks_normalization" in said.stdout
