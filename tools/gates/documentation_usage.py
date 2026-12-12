"""Draft D1/D2 entry content checks, offline and limited to explicit Markdown conventions.

ADR 0016 S1-S7, S9 and S10 (owner decision of 8 December 2026): the release-tag install, the Python
example, the notebook register, the PyTorch CPU index, protected anchors and the ``[documentation]``
table of the brick's register. Standard library and the local ``git`` only; no network.
"""

from __future__ import annotations

import ast
import json
import posixpath
import re
import subprocess
import tomllib
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import unquote, urlsplit

import doc_links

BRICKS = frozenset({
    "morphobricks-preprocessing", "morphobricks-normalization", "cellpatcher",
    "morphoobjects", "morphorelate", "fiberfeatures", "morphoembed",
    "morphofeature", "morphocoverage",
})
# Every shell-like fence is held to the shell restriction (ADR 0016 S3); ``console`` included.
# A shell session transcript: ``$ `` / ``> `` / ``PS> `` / ``% `` prompts; unprompted lines are output.
SESSIONS = frozenset({"console", "shell-session", "shellsession"})
PROMPT = re.compile(r"^[ \t]*(?:\$|>|PS(?: [^>\n]*)?>|%)[ \t]+")
# S3: words that start a command, so an unprompted line starting with one is not output (``pip``'s output
# starts with ``Collecting``, ``Successfully``...). The brick names and the brick's console scripts are added.
COMMANDS = frozenset({"python", "python3", "py", "pip", "pip3", "pipx", "uv", "uvx", "conda", "mamba",
                      "micromamba", "pixi", "poetry", "pdm", "git", "cd", "export", "set", "source", "sudo",
                      "jupyter", "pytest", "bash", "sh", "zsh", "docker", "make", "curl", "wget"})
VERSION_WORD = re.compile(r"v?[0-9]+(?:\.[0-9]+)*[.,:]?")
SHELL = frozenset({"bash", "sh", "shell", "console", "zsh", "fish", "shell-session", "shellsession",
                   "powershell", "pwsh", "ps1", "cmd", "bat", "batch"})
# S7: the one allowed index flag is the PyTorch CPU wheel index, before the requirement, on the same line.
TORCH_CPU = "https://download.pytorch.org/whl/cpu"
INSTALL = re.compile(
    r"python -m pip install (?:--extra-index-url " + re.escape(TORCH_CPU) + r" )?([\"'])([A-Za-z0-9_.-]+)"
    r"(?:\[[A-Za-z0-9_,.-]+\])? @ git\+https://github\.com/CellMigrationLab/([A-Za-z0-9_.-]+)\.git"
    r"@v([0-9]+\.[0-9]+\.[0-9]+)\1"
)
# S3, owner decision of 11 December 2026: in the entry guide a shell line may also run a MorphoBricks brick's
# console command (the brick's own ``[project.scripts]`` or one of ``BRICK_COMMANDS``), as written, with no
# shell operator, redirection, expansion or substitution. A ``<placeholder>`` (``<run folder>``) is not one.
# The console scripts the bricks declare, read from each brick's ``main`` on 11 December 2026
# (``[project.scripts]``, or CellPatcher's ``setup.py`` ``console_scripts``); normalization declares none.
BRICK_COMMANDS = frozenset({
    "cellpatcher", "fiberfeatures", "morphobricks-preprocessing", "morphocoverage", "morphoembed",
    "morphofeature", "morphoobjects", "morphorelate",
})
PLACEHOLDER = re.compile(r"<[A-Za-z][A-Za-z0-9_ .-]*>")
SHELL_OPERATOR = re.compile(r"[;&|`$<>]")
# S1: the exact visible line, in Installation, for a version that is not tagged yet.
UPCOMING = re.compile(r"Upcoming release: v([0-9]+\.[0-9]+\.[0-9]+) is not tagged yet\.")
TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")
# S1 everywhere in the two pages: any GitHub requirement or ``==`` pin of the brick names a version.
GIT_REF = re.compile(r"git\+(?:https?://|ssh://git@)(?:www\.)?github\.com[/:]CellMigrationLab/([A-Za-z0-9_.-]+?)(?:\.git)?"
                     r"@v?([0-9][^\s\"'`#)>\]]*)", re.I)
ARCHIVE = re.compile(r"github\.com/CellMigrationLab/([A-Za-z0-9_.-]+?)/archive/(?:refs/tags/)?v?([0-9][^\s\"'`#)>\]]*?)"
                     r"\.(?:zip|tar\.gz)", re.I)
# The same archive, served by GitHub's download host: ``codeload.github.com/<org>/<brick>/zip/refs/tags/<tag>``.
CODELOAD = re.compile(r"codeload\.github\.com/CellMigrationLab/([A-Za-z0-9_.-]+?)/(?:legacy\.)?(?:zip|tar\.gz)/"
                      r"(?:refs/tags/)?v?([0-9][^\s\"'`#)>\]]*)", re.IGNORECASE)
PIN = re.compile(r"(?<![\w.-])([A-Za-z0-9][A-Za-z0-9_.-]*)(?:\[[^\]\s]*\])?\s*(?:===?|~=|>=)\s*v?([0-9][^\s\"'`;,)>\]]*)")
INSTALLS = re.compile(r"\b(?:install|(?:uv|poetry|pixi|pdm|rye|hatch)\s+add)\b")
# Poetry's ``<brick>@X.Y.Z`` (``@^``, ``@~``), only on an ``add`` line and only a whole version, so that
# ``write to brick@2lab.org`` is not a pin (Spec PR 114 review).
ADDS = re.compile(r"\b(?:uv|poetry|pixi|pdm|rye|hatch)\s+add\b")
AT_PIN = re.compile(r"(?<![\w.-])([A-Za-z0-9][A-Za-z0-9_.-]*)(?:\[[^\]\s]*\])?@[\^~]?v?([0-9]+(?:\.[0-9]+)+)"
                    r"(?=[\s\"'`;,)>\]]|$)")
# S2: the marker on the line directly above the checked example, as fiberfeatures' tests/doc_blocks.py reads it.
EXAMPLE_MARKER = "<!-- usage: first-analysis -->"
SHELL_OUTS = frozenset({"os.system", "os.popen", "os.startfile", "get_ipython", "IPython.get_ipython"})
SHELL_OUT_PREFIXES = ("subprocess", "os.exec", "os.spawn", "os.posix_spawn")
DYNAMIC_IMPORTS = frozenset({"__import__", "importlib.import_module"})
# S6: every inline link of the section; notebook targets are normalised before they are classified.
LINK_TARGET = re.compile(r"(?<![!\\])\[[^\]\n]+\]\((?:<([^>\n]+)>|([^\s()]+))(?:\s+[^)]*)?\)")
NO_NOTEBOOK = "No user-facing notebook is available."
REGISTER = "tools/gates_register.toml"
TABLE = "documentation"
LISTS = ("user_notebooks", "other_notebooks", "protected_anchors")
KEYS = frozenset({"adopted", *LISTS})
Block = tuple[str, str, list[str], bool]  # section, language, lines, preceded by EXAMPLE_MARKER
Problem = tuple[str, str, str, int]


def name(value: str) -> str:
    """Normalize a distribution/repository name without executing package code."""
    return re.sub(r"[-_.]+", "-", value).lower()


def _setup_keyword(root: Path, keyword: str) -> str | None:
    tree = ast.parse((root / "setup.py").read_text(encoding="utf-8"))
    values = {kw.value.value for node in ast.walk(tree) if isinstance(node, ast.Call)
              and ((isinstance(node.func, ast.Name) and node.func.id == "setup")
                   or (isinstance(node.func, ast.Attribute) and node.func.attr == "setup"))
              for kw in node.keywords if kw.arg == keyword and isinstance(kw.value, ast.Constant)
              and isinstance(kw.value.value, str)}
    return next(iter(values)) if len(values) == 1 else None


def project_metadata(root: Path) -> tuple[str | None, str | None]:
    """Return the static ``(name, version)``; support CellPatcher's legacy literal ``setup.py``."""
    try:
        pyproject = root / "pyproject.toml"
        data = tomllib.loads(pyproject.read_text(encoding="utf-8")) if pyproject.is_file() else {}
        project = data.get("project", {})
        if isinstance(project.get("name"), str):
            version = project.get("version")
            return name(project["name"]), version if isinstance(version, str) else None
        found = _setup_keyword(root, "name")
        return (name(found) if found else None), _setup_keyword(root, "version")
    except (OSError, ValueError, SyntaxError):
        return None, None


def installed_brick(line: str) -> tuple[str, str] | None:
    """Return ``(distribution, version)`` of a canonical single-line release-tag install of a known brick."""
    match = INSTALL.fullmatch(line.strip())
    if match is None:
        return None
    package, repo = name(match[2]), name(match[3])
    return (package, match[4]) if package == repo and package in BRICKS else None


def git_tags(root: Path) -> list[str] | None:
    """The brick's ``vX.Y.Z`` tags, read with ``git tag`` in the checkout; None when git cannot list them."""
    try:
        result = subprocess.run(["git", "-C", str(root), "tag", "--list"], capture_output=True, text=True,
                                timeout=60, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return [tag for tag in result.stdout.split() if TAG.fullmatch(tag)]


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def read_register(root: Path) -> tuple[dict | None, list[str]]:
    """Return the brick's register (None when absent) and the problems of its ``[documentation]`` table."""
    path = root / REGISTER
    if not path.is_file():
        return None, []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        return {}, [f"{REGISTER} cannot be read: {exc}"]
    table = data.get(TABLE, {})
    if not isinstance(table, dict):
        return data, [f"[{TABLE}] must be a table"]
    problems = [f"[{TABLE}] unknown key {key!r}" for key in sorted(set(table) - KEYS)]
    if "adopted" in table and table["adopted"] is not True:
        problems.append(f"[{TABLE}] adopted must be true (opted in) or absent (inactive), not {table['adopted']!r}")
    for key in LISTS:
        value = table.get(key, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            problems.append(f"[{TABLE}] {key} must be a list of strings")
    return data, problems


def adopted(register: dict | None) -> bool:
    """S10: D1/D2 are active in a brick only when its register says ``[documentation] adopted = true``."""
    table = (register or {}).get(TABLE, {})
    return isinstance(table, dict) and table.get("adopted") is True


def _strings(register: dict | None, key: str) -> list[str]:
    table = (register or {}).get(TABLE, {})
    value = table.get(key, []) if isinstance(table, dict) else []
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def public_names(root: Path, register: dict | None, project: str | None) -> tuple[str | None, set[str] | None]:
    """Return the brick's import package and the literal ``__all__`` of its ``__init__.py``, read statically."""
    brick = (register or {}).get("brick", {})
    brick = brick if isinstance(brick, dict) else {}
    package = brick.get("package")
    if not isinstance(package, str):
        package = project.replace("-", "_") if project else None
    if package is None:
        return None, None
    try:
        init = root / str(brick.get("source", "src")) / package / "__init__.py"
        for node in ast.parse(init.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
                names = ast.literal_eval(node.value)
                if isinstance(names, (list, tuple)) and all(isinstance(n, str) for n in names):
                    return package, set(names)
    except (OSError, ValueError, SyntaxError):
        pass
    return package, None


def _qualified(node: ast.AST, aliases: dict[str, str]) -> str:
    """The dotted name ``node`` refers to, through imports, aliases and ``__import__("module")``."""
    if isinstance(node, ast.Attribute):
        base = _qualified(node.value, aliases)
        return f"{base}.{node.attr}" if base else ""
    if isinstance(node, ast.Name):
        return aliases.get(node.id, node.id)
    if (isinstance(node, ast.Call) and _qualified(node.func, aliases) in DYNAMIC_IMPORTS and node.args
            and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
        return node.args[0].value
    return ""


def _shell_out(qualified: str) -> bool:
    return qualified in SHELL_OUTS or any(qualified == prefix or qualified.startswith(prefix + ".")
                                          or (prefix.startswith("os.") and qualified.startswith(prefix))
                                          for prefix in SHELL_OUT_PREFIXES)


def example_problem(block: Block, package: str | None, public: set[str] | None) -> str | None:
    """S2: the example is marked, parses, imports the brick and calls one of its public names; no shell-outs."""
    if not block[3]:
        return f"Put {EXAMPLE_MARKER} on the line directly above the example; the brick's tests run that block."
    try:
        tree = ast.parse("\n".join(block[2]))
    except (SyntaxError, ValueError):
        return "The python example does not parse."
    if package is None or public is None:
        return "Cannot read the literal __all__ of the brick's package (<source>/<package>/__init__.py)."
    modules, functions = set(), set()
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        imported = [alias.name for alias in node.names] if isinstance(node, ast.Import) else (
            [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
        if any(module.split(".")[0] == "subprocess" for module in imported):
            return "The example must not use subprocess."
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    aliases[alias.asname] = alias.name
                else:
                    top = alias.name.split(".")[0]
                    aliases[top] = top
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                if alias.name == "*" and node.module.split(".")[0] in ("os", "subprocess"):
                    return "The example must not shell out (no star import of os or subprocess)."
                aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"
        if isinstance(node, ast.Import):
            modules.update(alias.asname or package for alias in node.names if alias.name == package)
        elif isinstance(node, ast.ImportFrom) and node.module == package and not node.level:
            functions.update(alias.asname or alias.name for alias in node.names if alias.name in public)
    calls = [node.func for node in ast.walk(tree) if isinstance(node, ast.Call)]
    # Every reference counts, called or not, so an alias such as ``run = os.system`` is refused too.
    if any(_shell_out(_qualified(node, aliases)) for node in ast.walk(tree)
           if isinstance(node, (ast.Name, ast.Attribute, ast.Call))):
        return "The example must not shell out (subprocess, os.system, os.popen, os.exec*, os.spawn*, get_ipython)."
    if any((isinstance(f, ast.Name) and f.id in functions)
           or (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in modules
               and f.attr in public) for f in calls):
        return None
    return f"The example must import {package} and call a name of its __all__."


def notebook_exists(root: Path, relative: str) -> bool:
    """A notebook path (relative to the root) names a local notebook under ``notebooks/`` with a code cell."""
    try:
        path = (root / relative).resolve()
        if not path.is_relative_to((root / "notebooks").resolve()) or not path.is_relative_to(root):
            return False
        data = json.loads(path.read_text(encoding="utf-8"))
        return isinstance(data, dict) and any(isinstance(c, dict) and c.get("cell_type") == "code"
                                             for c in data.get("cells", []))
    except (OSError, ValueError, RuntimeError, TypeError):
        return False


def notebook_register(root: Path, register: dict | None) -> list[str]:
    """S6: every notebook under ``notebooks/`` is classified once, as a user notebook or another notebook."""
    if register is None:
        return [f"No {REGISTER}: the brick cannot show which notebooks are user-facing."]
    table = register.get(TABLE, {})
    if not isinstance(table, dict) or "user_notebooks" not in table or "other_notebooks" not in table:
        return [f"[{TABLE}] must list user_notebooks and other_notebooks (either may be empty)."]
    user, other = _strings(register, "user_notebooks"), _strings(register, "other_notebooks")
    problems = [f"{path} is listed twice" for path in sorted(set(user) & set(other))]
    problems += [f"{path} is not a notebook with a code cell under notebooks/" for path in user
                 if not notebook_exists(root, path)]
    problems += [f"{path} does not exist" for path in other if not (root / path).is_file()]
    folder = root / "notebooks"
    found = {path.relative_to(root).as_posix() for path in folder.rglob("*.ipynb")
             if ".ipynb_checkpoints" not in path.parts} if folder.is_dir() else set()
    problems += [f"{path} is in neither user_notebooks nor other_notebooks"
                 for path in sorted(found - set(user) - set(other))]
    return problems


def install_problems(version: str | None, versions: list[str], prose: list[str], tags: list[str] | None) -> list[str]:
    """S1: the brick's install tag equals its package version and exists, or is marked as the upcoming release."""
    if version is None:
        return ["Cannot read the static package version ([project].version or setup.py version=)."]
    problems = [f"Install tag v{found} differs from the package version {version}."
                for found in sorted(set(versions)) if found != version]
    marked = {match[1] for line in prose if (match := UPCOMING.fullmatch(line.strip()))}
    if tags is None:
        return problems + ["Cannot list the brick's git tags (git tag); D2 never skips this check."]
    if not tags:
        return problems + ["The checkout holds no vX.Y.Z tag: fetch the tags (git fetch --tags) before D2."]
    if f"v{version}" in tags:
        if marked:
            problems.append(f"v{version} exists: remove the 'Upcoming release' line.")
    elif marked != {version}:
        problems.append(f"v{version} is not a tag of the brick: tag it, or write exactly "
                        f"'Upcoming release: v{version} is not tagged yet.'")
    elif _version(version) <= max(_version(tag[1:]) for tag in tags):
        problems.append(f"v{version} is not newer than every existing tag, so it is not the upcoming release.")
    return problems


def own_versions(lines: list[str], project: str | None) -> list[tuple[int, str]]:
    """S1 everywhere: ``(line, version)`` of each install of the brick itself that names a version.

    A ``git+https://github.com/CellMigrationLab/<brick>@<ref>`` requirement anywhere, or a
    ``<brick>==X.Y.Z`` pin on a line that installs, in any fence, inline code or prose.
    """
    found: list[tuple[int, str]] = []
    if project is None:
        return found
    for number, line in enumerate(lines, 1):
        found += [(number, match[2]) for pattern in (GIT_REF, ARCHIVE, CODELOAD) for match in pattern.finditer(line)
                  if name(match[1]) == project]
        if INSTALLS.search(line):
            found += [(number, match[2]) for match in PIN.finditer(line) if name(match[1]) == project]
        if ADDS.search(line):
            found += [(number, match[2]) for match in AT_PIN.finditer(line) if name(match[1]) == project]
    return found


def mention_problems(version: str | None, mentions: list[tuple[int, str]], upcoming: list[str],
                     tags: list[str] | None) -> list[str]:
    """S1 for an install of the brick outside the guide's checked Installation: never an invented tag.

    The named version is the package version, and that version is a tag or the upcoming release that
    the guide's **Installation** marks. Unreadable or missing tags are reported by D2's install check.
    """
    if not mentions:
        return []
    if version is None:
        return ["Cannot read the static package version ([project].version or setup.py version=)."]
    problems = [f"line {number}: install of v{found} differs from the package version {version}."
                for number, found in mentions if found != version]
    marked = {match[1] for line in upcoming if (match := UPCOMING.fullmatch(line.strip()))}
    if tags and f"v{version}" not in tags and marked != {version} and any(f == version for _, f in mentions):
        problems.append(f"v{version} is not a tag of the brick, and the guide's Installation does not mark it "
                        "as the upcoming release.")
    return problems


def notebook_link(raw: str, page: str = "docs/usage.md") -> str | None:
    """The repository-relative, normalised path of a local notebook link of ``page``; None for anything else.

    ``./../notebooks/X.ipynb``, ``../notebooks/X.ipynb#top`` and ``/notebooks/X.ipynb`` all name
    ``notebooks/X.ipynb``; a path that leaves the repository keeps its leading ``..``.
    """
    link = urlsplit(raw)
    if link.scheme or link.netloc:
        return None
    path = unquote(link.path)
    if not path.lower().endswith(".ipynb"):
        return None
    joined = path.lstrip("/") if path.startswith("/") else posixpath.join(posixpath.dirname(page), path)
    return posixpath.normpath(joined)


def notebook_problems(root: Path, register: dict | None, prose: list[str]) -> list[tuple[str, str]]:
    """S6: the register classifies the notebooks; the guide links a user notebook or states there is none."""
    problems = [("notebook-register", detail) for detail in notebook_register(root, register)]
    if problems:
        return problems
    links = [link for line in prose for match in LINK_TARGET.finditer(line)
             if (link := notebook_link(match[1] or match[2])) is not None]
    absent = any(line.strip() == NO_NOTEBOOK for line in prose)
    user = {posixpath.normpath(path) for path in _strings(register, "user_notebooks")}
    if user and not (links and all(link in user for link in links) and not absent):
        return [("notebook-link", "Link a notebook of [documentation] user_notebooks, and only those; state no absence.")]
    if not user and (links or not absent):
        return [("notebook-link", f"No user notebook is listed: write exactly '{NO_NOTEBOOK}' and link no notebook.")]
    return []


def console_scripts(root: Path) -> set[str]:
    """The brick's own command names, ``[project.scripts]`` of its ``pyproject.toml``, read statically."""
    try:
        data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return set()
    scripts = data.get("project", {}).get("scripts", {}) if isinstance(data.get("project"), dict) else {}
    return {script for script in scripts if isinstance(script, str)} if isinstance(scripts, dict) else set()


def session_commands(lines: list[str], commands: Iterable[str] = ()) -> list[str]:
    """The commands of a ``console`` session: prompts removed and, when the block uses prompts, output dropped.

    An unprompted line that starts with a command word, written exactly (``COMMANDS``, a brick, or one of
    ``commands``; commands are case-sensitive, so ``Python 3.11 detected`` is output), is a command written
    without its prompt, never output, so it is kept (Spec issue 111). A brick or command name followed by a
    version (``fiberfeatures 0.9.0 installed``) is output.
    """
    known = COMMANDS | BRICKS | set(commands)
    kept = []
    for line in lines:
        if kept and kept[-1].rstrip().endswith("\\") and not PROMPT.match(line):
            kept.append(line)  # the continuation of a command, never output
        elif match := PROMPT.match(line):
            kept.append(line[match.end():])
        elif ((words := line.split()) and posixpath.basename(words[0]) in known
              and not (len(words) > 1 and VERSION_WORD.fullmatch(words[1]))):
            kept.append(line)
    return kept if any(PROMPT.match(line) for line in lines) else lines


def brick_commands(lines: list[str], scripts: set[str]) -> list[str]:
    """``lines`` without the brick console commands (S3, entry guide only), continued lines included.

    A command is one whose first word, exactly as written, is in ``scripts`` and that holds no ``;``, ``&``,
    ``|``, backtick, ``$`` (expansion, substitution), ``<`` or ``>`` (redirection, process substitution)
    once its ``<placeholder>`` words are removed. A line ending in ``\\`` continues it.
    """

    def operator(text: str) -> bool:
        return SHELL_OPERATOR.search(PLACEHOLDER.sub("", text)) is not None

    kept, continued, joined = [], False, ""
    for line in lines:
        if continued:
            joined += " " + line.rstrip().removesuffix("\\")
            continued = line.rstrip().endswith("\\")
            if not continued and operator(joined):
                kept.append(joined)
            continue
        words = line.split()
        if words and words[0] in scripts and not operator(line):
            joined, continued = line.rstrip().removesuffix("\\"), line.rstrip().endswith("\\")
            continue
        kept.append(line)
    if continued:
        kept.append(joined)  # a continuation with nothing after it is refused
    return kept


def content_findings(root: Path, file: str, blocks: list[Block], prose: dict[str, list[str]],
                     register: dict | None, source: list[str] = (), upcoming: list[str] | None = None) -> list[Problem]:
    """Check canonical installs, Python-first examples and notebook discovery.

    ``source`` holds the page's lines, searched for every install of the brick (S1 everywhere);
    ``upcoming`` is the guide's **Installation** prose, where an upcoming release is marked.
    """
    problems: list[Problem] = []
    versions: list[str] = []
    bad_shell: dict[str, int] = {}
    project, version = project_metadata(root)
    scripts = console_scripts(root) | ({project} if project else set())  # ``project``: normalised, as BRICKS
    for section, language, lines, _ in blocks:
        if language not in SHELL:
            continue
        lines = session_commands(lines, scripts) if language in SESSIONS else lines
        if file == "docs/usage.md":
            lines = brick_commands(lines, console_scripts(root) | BRICK_COMMANDS)
        for line in lines:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            found = installed_brick(line)
            if found is None:
                bad_shell[section] = bad_shell.get(section, 0) + 1
            elif section == "Installation" and found[0] == project:
                versions.append(found[1])
    for section, count in sorted(bad_shell.items()):
        problems.append((section, "shell-example", f"{count} noncanonical shell line(s): keep only tagged brick pip installs and, in docs/usage.md, the brick console commands; move development and other shell commands to advanced documentation.", count))
    mentions = own_versions(list(source), project)
    if file != "docs/usage.md":
        tags = git_tags(root) if mentions else None
        for detail in mention_problems(version, mentions, upcoming or [], tags):
            problems.append(("<page>", "install-tag", detail, 1))
        return problems
    if project not in BRICKS or not versions:
        problems.append(("Installation", "tagged-install", "Include the current brick's tagged GitHub pip install in a shell fence; package identity must match static packaging metadata.", 1))
    else:
        # The checked install of Installation, and every other install of the brick in the guide (S1).
        versions += [found for _, found in mentions]
        for detail in install_problems(version, versions, prose.get("Installation", []), git_tags(root)):
            problems.append(("Installation", "install-tag", detail, 1))
    examples = [block for block in blocks if block[0] == "Your first analysis" and block[1] == "python"]
    detail = example_problem(examples[0], *public_names(root, register, project)) if examples else (
        "Include a python fenced example; a command-line example may follow it, never replace it.")
    if detail is not None:
        problems.append(("Your first analysis", "python-example", detail, 1))
    for rule, detail in notebook_problems(root, register, prose.get("Your first analysis", [])):
        problems.append(("Your first analysis", rule, detail, 1))
    return problems


def protected_anchors(root: Path, register: dict | None) -> list[str]:
    """S9: each ``path#anchor`` the register protects (anchors generated references use) still resolves."""
    problems: list[str] = []
    cache: dict = {}
    for entry in _strings(register, "protected_anchors"):
        path, _, anchor = entry.partition("#")
        if not path or not anchor:
            problems.append(f"{entry}: name an anchor as path#anchor")
            continue
        if not path.lower().endswith(".md"):
            # Only Markdown anchors can be checked; an unchecked anchor is never silently accepted.
            problems.append(f"{entry}: protect an anchor of a Markdown (.md) file")
            continue
        problem = doc_links.resolve(root, root / "README.md", entry, cache)
        if problem is not None:
            problems.append(problem)
    return problems
