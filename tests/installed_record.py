"""What pip records about an installed package (PEP 610 ``direct_url.json``), for the install cells.

The notebooks' install cells reuse an installed preprocessing only when this record names
``REPOSITORY`` at ``RELEASE_REF`` (issue #371). :func:`install_record_double` answers
``importlib.metadata.distribution`` from a test's ``state.direct_url``, and :func:`pip_install`
changes them as real pip does.
"""

import importlib.metadata
import json
import re
import sys
import tomllib
from pathlib import Path

DISTRIBUTION = "morphobricks-preprocessing"
NORMALIZATION = "morphobricks-normalization"
PINNED_VERSION = "0.13.0a2"
"""The version both notebooks' RELEASE_REF commits hold."""


def git_record(commit, url):
    """Return the direct_url.json pip writes for an install from Git at ``commit``."""
    return json.dumps({"url": url, "vcs_info": {"vcs": "git", "commit_id": commit}})


def editable_record(folder):
    """Return the direct_url.json pip writes for an editable install of ``folder``."""
    return json.dumps({"url": folder.as_uri(), "dir_info": {"editable": True}})


def install_record_double(monkeypatch, state):
    """Answer ``distribution(name).read_text("direct_url.json")`` from ``state.direct_url``.

    ``state.direct_url`` is preprocessing's file's text, None for no file, or an exception to
    raise; another package's is ``state.direct_urls[name]`` when the test sets it (no file
    otherwise). A package missing from ``state.versions`` is not installed. ``locate_file``
    answers from ``state.site``, the folder pip installed into.
    """

    class Distribution:
        def __init__(self, name):
            self.name = name

        def read_text(self, filename):
            assert filename == "direct_url.json"
            record = state.direct_url
            if self.name != DISTRIBUTION:
                record = getattr(state, "direct_urls", {}).get(self.name)
            if isinstance(record, Exception):
                raise record
            return record

        def locate_file(self, path):
            return state.site / path

        @property
        def requires(self):  # the Requires-Dist pip wrote (requirements_double)
            return list(getattr(state, "requires", [])) if self.name == DISTRIBUTION else []

    def distribution(name):
        if name not in state.versions:
            raise importlib.metadata.PackageNotFoundError(name)
        return Distribution(name)

    monkeypatch.setattr(importlib.metadata, "distribution", distribution)


def loaded_packages_double(monkeypatch, state):
    """Map modules to the packages of ``state.versions``, and load the installed versions.

    ``packages_distributions()`` gives each package under its own name, or under the module
    ``state.modules`` gives it (Pillow's ``PIL``). The kernel has loaded the installed versions:
    normalization's module is hidden (a test that needs it loaded sets it), and ipywidgets,
    which every run of the cells imports, reports the installed version.
    """
    import ipywidgets

    state.modules = {}

    def packages_distributions():
        return {state.modules.get(name, name.replace("-", "_")): [name] for name in state.versions}

    monkeypatch.setattr(importlib.metadata, "packages_distributions", packages_distributions)
    monkeypatch.delitem(sys.modules, "morphobricks_normalization", raising=False)
    monkeypatch.setattr(ipywidgets, "__version__", state.versions["ipywidgets"])


def pip_install(state, command):
    """Do to ``state`` what real pip does with ``command`` for the pinned preprocessing.

    pip takes an installed package of the same version as already satisfied, whatever commit it
    came from, and keeps it with its record unless the command forces a reinstall (the #371
    review, with pip 24.1.2 and 26.3). A forced reinstall must not reinstall the dependencies
    (numpy, loaded by a running kernel), so it always comes with ``--no-deps``.
    """
    _meet_ranges(state, command)
    target = next((word for word in command if " @ git+" in word), None)
    if target is None:
        return
    forced = "--force-reinstall" in command
    assert not forced or "--no-deps" in command, command
    url, commit = target.split(" @ git+", 1)[1].rsplit("@", 1)
    if forced or state.versions.get(DISTRIBUTION) != PINNED_VERSION:
        state.versions[DISTRIBUTION] = PINNED_VERSION
        state.direct_url = git_record(commit, url)


FORCED = ["install", "--disable-pip-version-check", "--force-reinstall", "--no-deps"]
"""The words of the install cells' forced reinstall after ``-m pip``."""


def forced_then_installed(commands, target):
    """Assert ``commands`` are the forced reinstall of ``target`` (no dependencies), then the
    install of ``target`` that adds what is missing; return the latter."""
    force, install = commands
    assert force[1:3] == ["-m", "pip"] and force[3:] == [*FORCED, target]
    assert install[-1] == target and "--force-reinstall" not in install
    return install


def release_requirements(root):
    """Return the requirements ``root``'s ``pyproject.toml`` declares, as pip's metadata lists
    them (``Requires-Dist``): the dependencies, then each extra's with its ``extra`` marker."""
    project = tomllib.loads((Path(root) / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    extras = project["optional-dependencies"]
    return [
        *project["dependencies"],
        *(f"{text} ; extra == '{extra}'" for extra in extras for text in extras[extra]),
    ]


def floor(text):
    """Return the lowest version a requirement ``text`` allows (its ``>=``), or ``1.0``."""
    from packaging.requirements import Requirement

    found = [spec.version for spec in Requirement(text).specifier if spec.operator == ">="]
    return found[0] if found else "1.0"


def requirements_double(state, root):
    """Give preprocessing's metadata (``distribution(...).requires``) ``state.requires``.

    ``state.requires`` starts as ``root``'s requirements (:func:`release_requirements`), each
    requirement installed at the version this process loaded, else at its floor (kept where the
    test set one), and normalization
    (``state.pinned_normalization``, the version of its pin) recorded by pip at the commit its
    direct reference pins (``state.normalization``: its URL and commit; #533).
    """
    from packaging.requirements import Requirement

    state.requires = release_requirements(root)
    state.direct_urls = getattr(state, "direct_urls", {})
    state.pinned_normalization = state.versions.setdefault(NORMALIZATION, "0.12.1")
    for text in state.requires:
        wanted = Requirement(text)
        module = sys.modules.get(wanted.name.replace("-", "_"))
        state.versions.setdefault(wanted.name, getattr(module, "__version__", floor(text)))
        if wanted.url and wanted.name == NORMALIZATION:
            url, commit = wanted.url.removeprefix("git+").rsplit("@", 1)
            state.normalization = (url, commit)
            state.direct_urls[NORMALIZATION] = git_record(commit, url)


def _meet_ranges(state, command):
    """Do what pip's resolver does to the release's requirements an install names (#533).

    Without ``--no-deps``, each requirement of the extras the command's last word names that
    is installed outside its range, or not installed, is installed at its floor; normalization
    of another version than the pinned one is installed at the pinned commit. Normalization of
    the pinned version from another commit is kept, as pip keeps it (only a forced reinstall
    replaces it).
    """
    from packaging.requirements import Requirement

    if "--no-deps" in command:
        return
    extras = re.findall(r"\[([^\]]*)\]", command[-1])
    selected = ("", *(extras[0].split(",") if extras else ()))
    for text in getattr(state, "requires", ()):
        wanted = Requirement(text)
        if wanted.marker and not any(wanted.marker.evaluate({"extra": e}) for e in selected):
            continue
        installed = state.versions.get(wanted.name)
        if wanted.url:
            if installed != state.pinned_normalization:
                state.versions[wanted.name] = state.pinned_normalization
                url, commit = state.normalization
                state.direct_urls[wanted.name] = git_record(commit, url)
        elif installed is None or not wanted.specifier.contains(installed, prereleases=True):
            state.versions[wanted.name] = floor(text)
