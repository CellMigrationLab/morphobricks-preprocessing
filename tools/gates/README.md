# The shared ADR 0014 gates

**Do not edit this folder in a brick.** It is a byte-exact, pinned copy of
[MorphoBricks-Spec](https://github.com/CellMigrationLab/MorphoBricks-Spec) `tools/gates/`, written by the
Spec's `tools/vendor_gates.py` with its pin in `tools/gates.PIN` ([ADR 0014](https://github.com/CellMigrationLab/MorphoBricks-Spec/blob/main/docs/adr/0014-single-route.md)
S9). A defect or a new need is fixed in the Spec, then every brick re-pins.

| File | What |
|---|---|
| `scan.py` | The source scanners: G4 primitives, G5 duplicates, G6 constants, G8 layers, G9 thin wrappers |
| `gates.py` | The runner: reads the brick, checks G3, G7, G10 and (through `entry_gates.py` and `cross_brick.py`) G11-G15, applies the baseline rules (G2) and G1 |
| `equivalence.py` | For the brick's route tests (S6, G10): what "identical" means between two routes |
| `fast_variants.py` | For the brick's fast-variant tests (S2, G7): the edge-case inputs and the comparison |
| `notebooks.py` | G9's notebook execution: every notebook, top to bottom, in a fresh kernel |
| `entry_gates.py` | G11-G14 (ADR 0014 S10): entry defaults, shared settings, refusal codes, route comparison |
| `cross_brick.py` | G15 (ADR 0014 S11, ADR 0018): private names of other bricks |
| `spec_defaults.toml`, `shared_keys.toml`, `refusal_codes.toml` | The Spec data G11-G13 read: ADR 0007's closed list of defaults, the shared settings' constraints, the `ENTRY_*`/`RUN_FOLDER_*` codes; each entry cites its ADR row |
| `code_rules.py` | The MorphoBricks code standards Ruff does not check (file and function size, layers, ownership) |

`gates.py`, `scan.py`, `cross_brick.py` and `code_rules.py` are standard library only; `equivalence.py` and `fast_variants.py`
import `numpy`/`pandas` when they compare arrays or tables, and `notebooks.py` needs `nbclient`, `nbformat` and
`ipykernel`. Python 3.11 or newer.

**Run the gates on Python 3.11** whenever the verdict counts: brick CI, the owner's local gate,
release evidence and every baseline written or lowered. The scripts run on 3.11 or newer. G5's
clone sizes are the same on every version since an f-string counts as one token, as in 3.11
(3.12 and later split it, PEP 701;
[#103](https://github.com/CellMigrationLab/MorphoBricks-Spec/issues/103)). The brick baselines
are in 3.11 sizes. Never grow or regenerate a baseline to absorb a version difference.

## In a brick

What the brick keeps, beside this folder:

- `tools/gates_register.toml`: the register of its canonical math (G3) and the gates' configuration;
  template: the Spec's `tools/brick_templates/gates_register.toml`;
- `tools/gates_baseline.json`: the known exceptions (G2), `{"schema": 1, "entries": {}}` when there are none;
- `[tool.morphobricks.code-rules.layers]` in `pyproject.toml`: each module's layer (G8), as for `code_rules.py`;
- its route-equivalence tests (S6, G10), named in the register;
- `tests/test_gates_pin.py`: the offline pin test (the Spec's `tools/brick_templates/test_gates_pin.py`).

Commands, from the brick's root:

```bash
python tools/gates/gates.py
```

```bash
python tools/gates/gates.py --check-against origin/main --test-report report.xml
```

- with no option: every gate against the baseline. Exit 1 on any problem, including a gate that cannot run (G1);
- `--check-against REF`: G2. Every baseline the register named at `REF` is compared with the one it names
  now (a renamed baseline is still compared, a dropped one is a loosening); a new entry (size 0 included) or a
  grown one fails, and one old entry is the history of one renamed entry only. The register is compared with
  `REF`'s too: a raised limit, a new primitive home, a removed constant, math entry, fast variant, route,
  refusal or wrapper rule, a constant's value changed, a literal scan turned off, a changed route callable or
  a new row callable, a new display call, a notebook excluded or allowed a tag, a changed `[brick]` folder all
  fail. An `Owner-decision: ...` trailer in a commit of `REF..HEAD` admits **only the items it names**, each in
  backticks (see [Owner decisions](#owner-decisions-g2)), printed with the decision. A `REF` that is not
  available fails;
- `--test-report XML`: G1, every test the gates rely on (route rows, refusals, fast-variant tests) passed in a
  JUnit report (`pytest --junitxml=report.xml`); skipped, xfailed, failed, errored or absent (deselected)
  fails, and so does a test its suite lists without running it (`pytest --setup-only`: the suite's counts show
  fewer passes than the tests it lists);
- `--lower-baseline`: lower entries to the code and drop fixed ones; it never adds or raises an entry. Like
  `--write-baseline`, it exits 1 while a problem that is never baselined (G1, G3, the register) remains;
- `--rename OLD=NEW` (repeatable): move the entries of `file::function` `OLD` (and its methods) to `NEW` when
  code moves or is renamed; each records `renamed_from`, so `--check-against` compares it with its old entry;
- `--write-baseline --reason TEXT`: the explicit regeneration of G2 (a brick's first baseline, its audit, or a
  raise the owner decided). Known entries keep their reason; `--check-against` still refuses the new ones
  unless a commit carries the owner's decision as an `Owner-decision:` trailer naming them;
- `--list`: print every finding, baselined or not.

Wiring (G1): `tools/check.py` runs `python tools/gates/gates.py`; CI on every pull request runs it with
`--check-against origin/${{ github.base_ref }}` (fetch the base first) and `--test-report` on the test run's
report, runs `python tools/gates/notebooks.py`, and checks the copy with
`python spec/tools/vendor_gates.py --into . --check`. A failing gate blocks the merge.

## The helpers for the brick's own tests

The brick's tests import them from the vendored folder (in `tests/conftest.py`:
`sys.path.insert(0, str(ROOT / "tools" / "gates"))`).

**Route equivalence (S6, G10).** The brick runs its routes; `equivalence` decides whether they agree:

```python
from equivalence import VOLATILE_KEYS, Volatile, assert_routes_identical, assert_same_refusal, read_output

volatile = Volatile(keys=(*VOLATILE_KEYS, r"_sha256$"), files=["*.log"])  # only what the brick lists
assert_routes_identical({"python": read_output(python_out, volatile), "cli": read_output(cli_out, volatile)})
assert_same_refusal({"python": lambda: run(empty), "cli": lambda: cli_refusal(main, [str(empty)])}, code="E_EMPTY")
```

Tables (DataFrames, `.parquet`, `.csv`, `.tsv`) must have the same columns (by position), dtypes, index (values,
dtype and names) and missing cells and bit-identical values (`0.0` is not `-0.0`; object cells compare types, so
`1` is not `True` and `None` is not `NaN`). CSV and TSV are read as text, with the run roots and timestamps
replaced in cells, and their layout (quoting, line endings) is compared too. Records (`.json`, `.jsonl`,
`.toml`) are compared after masking the volatile keys (default: the run's own timestamps and duration only;
`time_interval`, `exposure_time` or `track_duration` are compared; an `_at` key only when it names an event of
the run, `written_at`, `started_at`, `created_at`, `saved_at`, `checked_at`..., so `acquired_at` is compared; a date
alone is compared, a date with a time of day is masked) and replacing the run roots by `<ROOT>`;
every other file byte for byte, roots and timestamps replaced. A refusal is compared by its code (the
exception's `code`, else the first `UPPER_CASE` word of its message or output). `cli_refusal(main, argv)` turns
a command's non-zero exit, returned or raised, into a refusal with the code it printed. `route_differences` and
`assert_routes_identical` take a `compare` hook for an output whose equality is a scientific choice the test
states.

**Fast variants (S2, G7).**

```python
from fast_variants import check_fast_variant

def test_fast_d_equals_cohens_d():
    check_fast_variant(cohens_d, fast_d, make_args=lambda x: (x[:32], x[32:]))
```

It runs both functions on random, constant, missing (NaN), tied, all-missing, infinite, empty, extreme (the
dtype's limits, subnormals, `-0.0`) and offset (far from zero) inputs, for every `dtypes`, `shapes` and `seeds`
asked (integer dtypes get the cases an integer can hold), each function on a fresh copy of its input. It
requires equal outputs (type, structure, dtype, NaN equal to NaN, `0.0` not `-0.0`; exact unless the test gives
`rtol`/`atol` or a `compare` of its own) and the same exception class when the canonical function refuses.
`prepare` converts the fast function's arguments (a torch tensor). G7 counts only this check, imported from
`fast_variants`, called with the registered canonical function and fast variant; the S2 cases it runs (all
without `cases=`, else the literal ones listed) may be split between tests.

**Notebooks (G9).** `python tools/gates/notebooks.py` executes a copy of every notebook the register's
`[brick] notebooks` globs find (default: every `.ipynb` git tracks) in a fresh kernel, from the notebook's own
folder, with the package's source first on `PYTHONPATH` and `MORPHOBRICKS_NOTEBOOK_WORK` naming a temporary
folder for its outputs. It fails on any error output, a timeout, a replacement that no longer matches, a
`pip install` (the kernel refuses it, and the installed packages are compared before and after), a file written
into the checkout, and nbclient's `skip-execution`/`raises-exception` tags unless `allow_tags` allows them. The
register's `[notebooks]` declares per-notebook `replace`, `inject` (cells added `"first"`, after a title or an
index), `env`, `cwd` (`"{work}"`: run in the temporary folder, for a notebook that writes beside itself), `timeout`,
`allow_tags`, with `{root}`, `{work}` and `{notebook_dir}` filled in; and
`[[notebooks.excluded]]` with a `why` for a notebook CI cannot run. Brick tests can call
`notebooks.run_notebook(path, replace=..., inject=...)` directly.

**Code rules.** `code_rules.py` is the shared file every brick used to hold as `tools/code_rules.py`, kept
identical by a SHA-256 test. The brick's `tools/check.py` imports it from `tools/gates/`, and the pin test
replaces the SHA-256 test.

It does not catch two things. A function called while its module loads, whose import closes a cycle: the
package then fails with `ImportError` on import, and no cycle is reported. And `contextlib.suppress` reached
through another name (`c = contextlib`), another module's `contextlib`, or `importlib`.

## Owner decisions (G2)

A change that `--check-against` refuses (a baseline entry new or grown, a register loosening) is admitted by an
`Owner-decision:` trailer, in any commit of `REF..HEAD`, that names it. A trailer names an item by quoting its
**subject** in backticks; the rest of the line is the decision (who, when, why). One trailer may name several
items, and a change may carry several trailers. Each refused line prints the trailer that would admit it.

| Item | Subject | Example |
|---|---|---|
| a baseline entry | its key | `` `G6 src/pkg/reader.py::check literal ALPHA` `` |
| every entry of a baseline the change introduces (a first baseline only; an existing baseline's new or grown entries are named by their keys) | the baseline's path | `` `tools/gates_baseline.json` `` |
| a raised limit | `[limits] NAME` | `` `[limits] similarity` `` |
| a constant removed, its scan turned off, its value changed | `[[constants]] removed: NAME`, `[[constants]] literal scan turned off: NAME`, `[[constants]] value: NAME` | `` `[[constants]] literal scan turned off: HIGH` `` |
| any other register item | the printed line without its values: `TABLE CHANGE: ITEM` | `` `[primitives.homes] pkg.flow: *` ``, `` `[[routes]] removed: cli` ``, `` `[route_callables] cli` `` |

```text
Register dataset LOW and HIGH with the scan on

Owner-decision: `G6 src/pkg/dataset.py::load literal HIGH` `[[constants]] value: HIGH` decision 26 of 7 December 2026
```

Subjects are compared after collapsing white space; a subject must fit on the trailer's line. A trailer that
quotes no subject (the free text that admitted everything before 7 December 2026), or none of the items this change
raises, admits nothing and is printed as a note.

## The baseline

```json
{"schema": 1, "entries": {
  "G6 src/pkg/reader.py::check literal ALPHA": {
    "gate": "G6", "file": "src/pkg/reader.py", "function": "check", "what": "literal ALPHA",
    "size": 1, "reason": "audit of 5 December 2026: existing code; to shrink"}}}
```

A key holds no line number, so it stays stable while unrelated code moves. `size` is a count, a number of
statements, tokens or lines. An entry fails when the code exceeds it, and also when the code is below it (lower
it with `--lower-baseline`), so the baseline always equals the code.

## The register

| Table | Read by | Fields |
|---|---|---|
| `[brick]` | all | `package` (required); `source`, `notebooks`, `tests`, `exclude` (globs of fixtures not read), `baseline`, `other_baselines` |
| `[limits]` | G5, G9 | only stricter than ADR 0014: `min_body_statements` (6), `similarity` (0.85), `min_clone_tokens` (50), `max_cell_lines` (15), `max_command_statements` (25); a weaker, non-numeric or non-finite value fails |
| `[[math]]` | G3, G7 | `name`, `home`, `what`, `edge_rules`, `fast_variants = [{name, home}]` |
| `[[constants]]` | G3, G6 | `name`, `home`, `value` (of the type the home assigns: `2.0` for `X = 2.0`, `2` for `X = 2`); `scan_value = false` with `why` stops the literal scan of a common value (a second assignment is still refused) |
| `[primitives]` | G4 | `extra` (the brick's primitives); `[primitives.homes]` module = primitives it may call, `"*"` for all |
| `[wrappers]` | G8, G9 | `modules`, `layers` (code-rules layers that are wrappers), `commands` (fnmatch over `module.function`), `forbidden_imports`, `display_imports`, `display_calls` |
| `[route_callables]` | G10 | route name = the function a test calls to run it |
| `[[routes]]` | G10 | `name`, `ships` (`script:<name>`, `entry-point:<group>:<name>`, `notebook:<path>`), `tests`, `callables` (optional: the functions or classes a test runs this route through, such as a notebook's steps class) |
| `[[refusals]]` | G10 | `code`, `rule`, `applies_to` (route names), `tests` |
| `[[excluded_outputs]]` | G14 | `pattern` (a `Volatile(files=...)` glob), `why` |
| `[notebooks]` | G9 | `timeout`, `kernel`; `[[notebooks.run]]` `path`, `replace`, `inject`, `env`, `cwd`, `timeout`, `allow_tags`; `[[notebooks.excluded]]` `path`, `why` |

## What each gate checks

- **G3:** each math entry and fast variant whose home is in the package is defined there; each constant is
  assigned there with its value; every module and wrapper the register names exists. Never baselined.
- **G4:** calls of `scipy.stats`, `ttest_*`, `false_discovery_control`, `var`/`std` with `ddof`, the median of
  absolute deviations, the log of a ratio of means, permutation and resampling draws of a random generator, and
  `argsort` of random keys, plus the brick's `extra`, outside the homes named for them. Imports are followed
  through aliases (`from scipy import stats as st`, `import numpy.random as npr`, `from numpy.random import
  choice`); `from scipy.stats import *` is itself a finding. NumPy's positional `ddof` (5th argument) counts. A
  generator is a name like `rng`, `gen` or `random`, or any name bound to `default_rng`, `Generator`,
  `RandomState` or `random.Random` in the module. `ttest_*` is matched by name, as ADR 0014 lists it.
- **G5:** function bodies of 6 statements or more of the package (not of notebook cells, where G9 refuses a
  `def`) whose node sequence (names and literals removed) is equal or at least 0.85 similar; text clones of 50
  tokens or more between two functions or notebook cells, compared token by token.
- **G6:** a registered constant's name assigned twice in its home or at all outside it; its value as a function
  default, a comparison operand or a keyword argument in a module that does not import **that** constant (by
  name, under any alias or as `module.NAME`; importing another constant of the same value does not count).
  Assignments include unpacking, `:=` and loop targets; `obj.NAME = ...` and `obj[NAME] = ...` bind nothing. A
  literal matches only a value of its own type (Spec issue #105): `2` never matches `2.0`, so `len(x) < 2` is
  not a copy of `HIGH = 2.0`, while `len(x) >= 3` is a copy of `MIN_REPEATS = 3`. Plot and widget geometry
  keywords (`figsize`, `width`, `fontsize`, `step`...) are not scanned; `alpha`, `size`, `value`, `min` and `max`
  are. Positional arguments are not scanned (ADR 0014 G6 names defaults, comparisons and keywords).
- **G7:** each fast variant has tests that run `fast_variants.check_fast_variant` (read through the imports;
  a local function of that name is not it) on its registered canonical function and itself, together covering
  random data and constant, missing and tied values. Naming the functions or the cases is not a test of them.
- **G8:** core (`pure`, `io`) importing orchestration (`orchestration`, `ui`), the package root or a wrapper;
  orchestration importing a wrapper (it may import the package root); a wrapper importing a core module, a
  private module, or a private name of a module that is not itself a wrapper (a wrapper split into modules
  shares its own parts). A package module without a layer is a finding (no rule can be checked on it).
  `importlib.import_module("pkg.x")`, under any alias, counts as an import; another function named
  `import_module` does not. What a layer does inside itself (a pure module doing I/O) is `code_rules.py`'s.
- **G9:** notebook cells with `def`, `class`, `lambda`, loops, comprehensions, `raise`, imports outside the
  public API (a private module or name of the package included), the standard library and the display
  helpers, numerical calls, or more than 15 code lines; CLI commands of more than 25 statements or with
  definitions, loops, numerical calls or refusals of their own, and their modules' forbidden imports. Every
  console script of `pyproject.toml` is a command, named in `commands` or not. A command may raise
  `SystemExit` and re-raise or convert inside an `except`; any other `raise` is its own refusal. A cell is named by its
  `# @title` (or `#@title`); two cells with one title are a finding. A `%%bash` or `%%writefile` cell is not
  Python and is not read. A method call on a result (`table.groupby(...).mean()`) cannot be resolved without
  types and is left to review.
- **G9 (register):** every notebook is run or excluded with a `why`; `notebooks.py` runs them.
- **G10:** each shipped route has its register row and a test that runs it: the test, or a helper or fixture of
  its file at any depth, **calls** one of **that route's own** callables: its `[route_callables]` entry, its
  row's `callables` or the target of its `pyproject.toml` script or entry point (or hands it to a call,
  `cli_refusal(main, argv)`), starts its script in a `subprocess` call with a literal argument list
  (`["toy", ...]`, `[sys.executable, "-m", "toy.cli", ...]`; `-m` counts only as the interpreter's first option
  after `-I`, `-u`, `-X dev` and the like, never after `-c` or a script, nor for another program), or, for a
  notebook, names the notebook's file. Only code that can run counts: not a branch a literal condition
  excludes, code after a `return`/`raise`/`pytest.skip`, a loop over a literal empty collection, an operand
  `False and` skips or the handlers of a `try` whose body is `pass` (ChatGPT review cc).
  Another route's callable does not count: a Python-only test does not run the CLI or a notebook row (Spec
  issue 109). A reference is not
  a call (`assert main` runs nothing), and `subprocess.run` does not reach a route called `run`. Each declared
  refusal is reached on every route that applies it by a test that runs that route so **and** names
  the code. Every route callable is defined in the package; a test the register names exists. With
  `--test-report`, each passed. G10 checks that the routes are run, not that their outputs are compared (the
  shared comparison is `equivalence.py`'s; S10 G14 checks that it is used). G14 reads the test, its fixtures and
  the helpers and nested functions that code calls or hands to a call (a generator only when iterated, and by
  `next` only to its first `yield`; a hand-off to `map`, `filter` or `functools.partial` unless the wrapper is
  thrown away: an expression statement, or a name never read; a nested function run through a loop over a literal, `for f in [check]: f(o)`). It
  skips what its static reading sees cannot report a failure: code after a `return`, `raise`, `break`,
  `continue` or `pytest.skip`/`fail`/`xfail`/`exit`, or after a compound statement every path of which ends
  (`if c: return` / `else: return`, `with nullcontext(): return`, `try: return` / `finally: pass`,
  `for _ in [0]: return`, `while True:` without a `break`); a body under `pytest.raises`/`assertRaises`/
  `suppress` of an `AssertionError` (directly, through a name, a walrus, a tuple target, a class attribute
  or `self.X` set in `setUp`, an attribute only when every binding of it is one; the class and its set-up
  are read for this only, not for `Volatile(files=...)`, and bind only `self.X`, never a bare name); an `except` that catches it without raising again; a `finally` that returns,
  breaks or continues (it swallows the failures of the body, the handlers and the `else`); a branch a literal
  condition excludes; a `for` over a literal empty collection; an operand a literal one short-circuits
  (`False and check(o)`, `True or check(o)`); the handlers of a `try` whose body is `pass` only, and the
  `else` of one whose body always leaves; a lambda (Spec issues 109, 112; ChatGPT review cc).
  **G14 limits (left to review):** a neutraliser applied indirectly (`ExitStack.enter_context(raises(...))`, a
  file-local `@contextmanager` that wraps `raises`); a dead condition that depends on run-time values
  (`if os.environ.get(...)`); a named result mutated before its assert (`d.clear()`, `d[:] = []`); a rebound
  helper name (`assert_routes_identical = print`) or a monkeypatched one; a comparison run in another thread
  (`Thread(target=...)`); a comparison of a route with itself; `pytest.importorskip` (it skips only when the
  module is missing, so it is not a stop: G1's `--test-report` refuses the skipped test); a `with` body that
  ends by a `raise` is not terminal (a context may swallow it), and one under `raises`/`suppress` never is, while
  a hand-written context that swallows an exception before a `return` of its body is not seen; `any`/`all`
  stopping a generator early; a module-level helper run only through a loop over a literal
  (`for f in [_check]: f(o)`), which G10 does not follow either, and a call through a comprehension over one
  (`[f(o) for f in [check]]`) are not counted. Still counted: a lazy wrapper handed to any other call
  (`print(map(check, xs))`); a generator run by `next` whose comparison is in a `finally` (it runs only when the
  generator is closed, where its failure is ignored); a neutraliser held in a loop variable
  (`for cm in [pytest.raises(AssertionError)]: with cm: ...`); a `self.X` neutraliser set in a helper method
  or an autouse fixture rather than in a set-up method (only `setUp`, `asyncSetUp`, `setUpClass`, `setup_method`
  and `setup_class` are followed) is not seen, and the test counts. G14 does not prove the routes had the same input.
  **G10 limits:** a route callable is matched by its bare name (a file-local `def main` counts as the CLI); a
  callable the test monkeypatches still counts; a notebook named but not executed counts, and one found by
  `glob("*.ipynb")` does not; a CLI test that only runs `--help` counts; a route run in code whose reachability
  depends on run-time values (`if os.environ.get(...)`), or a `try` handler reached only when a call raises,
  counts; a command line built outside the
  `subprocess` call, or run with `shell=True`, is not read; a refusal counts on a route when one test of the
  refusal runs the route and names the code, even in different places. **G1 limits:** the JUnit report is not
  bound to a commit (CI must write it in the same job, on the same checkout), and a parametrized test some of
  whose cases were deselected passes on the cases that ran.
- **G15:** a private name (one leading underscore) of another brick's package, reached by an import, an attribute,
  `getattr` or `import_module` with a constant, or handed out by an entry point the brick declares for another brick. It
  reads every Python file git tracks (a file that does not parse fails, G1; name a broken fixture in `[brick] exclude`) and
  the notebooks. Its key is `G15 file::function pkg.module._name`, its size the number of uses. The bricks' packages
  are listed in `cross_brick.py`. **Not seen:** `y = x` then `y._name`, members of a call's result or an object, a path
  inside a string, a name imported in one notebook cell and used in another.

What the gates do not catch is in ADR 0014 S7: two formulas that compute one quantity with different
primitives. Review still checks new math against the register.

## Proposed documentation gates D1/D2 (required before a release tag)

[ADR 0016](../../docs/adr/0016-federated-documentation.md) and its [documentation standard](../../docs/documentation-standard.md) propose a common README and standalone entry guide for every software brick. The draft `documentation.py` and `documentation_usage.py` (with `doc_links.py`, shared with `tools/check_doc_links.py`) check the two source Markdown files offline. They are vendored with this folder but inactive in a brick until its register opts in with `[documentation] adopted = true` (ADR 0016 D-E, S10); their findings are never baselined. Shared notebook-cell composition (ADR 0016 D-G) is deferred until after the coordinated release. Run `python tools/gates/documentation.py --audit /path/to/brick` for an audit. Spec self-tests: `python -I -m unittest discover -s tools -p test_documentation.py -v`. This draft is not called by `gates.py`; it does not change G1-G14, CI or baseline rules. A brick's version is not tagged while D1 or D2 fails (ADR 0016 S11, owner decision of 15 December 2026).
