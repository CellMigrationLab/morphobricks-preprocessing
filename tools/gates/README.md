# The shared ADR 0014 gates

**Do not edit this folder in a brick.** It is a byte-exact, pinned copy of
[MorphoBricks-Spec](https://github.com/CellMigrationLab/MorphoBricks-Spec) `tools/gates/`, written by the
Spec's `tools/vendor_gates.py` with its pin in `tools/gates.PIN` ([ADR 0014](https://github.com/CellMigrationLab/MorphoBricks-Spec/blob/main/docs/adr/0014-single-route.md)
S9). A defect or a new need is fixed in the Spec, then every brick re-pins.

| File | What |
|---|---|
| `scan.py` | The source scanners: G4 primitives, G5 duplicates, G6 constants, G8 layers, G9 thin wrappers |
| `gates.py` | The runner: reads the brick, checks G3, G7 and G10, applies the baseline rules (G2) and G1 |
| `equivalence.py` | For the brick's route tests (S6, G10): what "identical" means between two routes |
| `fast_variants.py` | For the brick's fast-variant tests (S2, G7): the edge-case inputs and the comparison |
| `notebooks.py` | G9's notebook execution: every notebook, top to bottom, in a fresh kernel |
| `code_rules.py` | The MorphoBricks code standards Ruff does not check (file and function size, layers, ownership) |

`gates.py`, `scan.py` and `code_rules.py` are standard library only; `equivalence.py` and `fast_variants.py`
import `numpy`/`pandas` when they compare arrays or tables, and `notebooks.py` needs `nbclient`, `nbformat` and
`ipykernel`. Python 3.11 or newer.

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
  grown one fails. The register is compared with `REF`'s too: a raised limit, a new primitive home, a removed
  constant, fast variant, route, refusal or wrapper rule, a literal scan turned off, a new display call, a
  notebook excluded or allowed a tag, a changed `[brick]` folder all fail. An `Owner-decision: ...` trailer in
  a commit of `REF..HEAD` admits them, printed with the decision. A `REF` that is not available fails;
- `--test-report XML`: G1, every test the gates rely on (route rows, refusals, fast-variant tests) passed in a
  JUnit report (`pytest --junitxml=report.xml`); skipped, failed or absent fails;
- `--lower-baseline`: lower entries to the code and drop fixed ones; it never adds or raises an entry;
- `--rename OLD=NEW` (repeatable): move the entries of `file::function` `OLD` (and its methods) to `NEW` when
  code moves or is renamed; each records `renamed_from`, so `--check-against` compares it with its old entry;
- `--write-baseline --reason TEXT`: the explicit regeneration of G2 (a brick's first baseline, its audit, or a
  raise the owner decided). Known entries keep their reason; `--check-against` still refuses the new ones
  unless a commit carries the owner's decision as an `Owner-decision:` trailer;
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
`time_interval`, `exposure_time` or `track_duration` are compared) and replacing the run roots by `<ROOT>`;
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
`prepare` converts the fast function's arguments (a torch tensor). G7 accepts a test that calls it without
`cases=`.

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
| `[[constants]]` | G3, G6 | `name`, `home`, `value`; `scan_value = false` with `why` stops the literal scan of a common value (a second assignment is still refused) |
| `[primitives]` | G4 | `extra` (the brick's primitives); `[primitives.homes]` module = primitives it may call, `"*"` for all |
| `[wrappers]` | G8, G9 | `modules`, `layers` (code-rules layers that are wrappers), `commands` (fnmatch over `module.function`), `forbidden_imports`, `display_imports`, `display_calls` |
| `[route_callables]` | G10 | route name = the function a test calls to run it |
| `[[routes]]` | G10 | `name`, `ships` (`script:<name>`, `entry-point:<group>:<name>`, `notebook:<path>`), `tests` |
| `[[refusals]]` | G10 | `code`, `rule`, `applies_to` (route names), `tests` |
| `[notebooks]` | G9 | `timeout`, `kernel`; `[[notebooks.run]]` `path`, `replace`, `inject`, `env`, `cwd`, `timeout`, `allow_tags`; `[[notebooks.excluded]]` `path`, `why` |

## What each gate checks

- **G3:** each math entry and fast variant whose home is in the package is defined there; each constant is
  assigned there with its value; every module and wrapper the register names exists. Never baselined.
- **G4:** calls of `scipy.stats`, `ttest_*`, `false_discovery_control`, `var`/`std` with `ddof`, the median of
  absolute deviations, the log of a ratio of means, permutation and resampling draws of a random generator, and
  `argsort` of random keys, plus the brick's `extra`, outside the homes named for them. Imports are followed
  through aliases (`from scipy import stats as st`, `import numpy.random as npr`, `from numpy.random import
  choice`); `from scipy.stats import *` is itself a finding.
- **G5:** function bodies of 6 statements or more whose node sequence (names and literals removed) is equal or
  at least 0.85 similar; text clones of 50 tokens or more between two functions or notebook cells.
- **G6:** a registered constant's name assigned outside its home; its value as a function default, a comparison
  operand or a keyword argument in a module that does not import it. Assignments include unpacking, `:=`
  and loop targets. Plot geometry keywords (`figsize`, `width`, `fontsize`...) are not scanned; `alpha`,
  `size`, `value`, `min` and `max` are.
- **G7:** each fast variant has a test that names it and its canonical function and covers random data and
  constant, missing (NaN) and tied values, named as whole words (`equal_nan` or `properties` do not count); or
  that calls `check_fast_variant` without `cases=`, the recommended form.
- **G8:** core (`pure`, `io`) importing orchestration (`orchestration`, `ui`), the package root or a wrapper;
  orchestration importing a wrapper (it may import the package root); a wrapper importing a core module, a
  private module, or a private name of a module that is not itself a wrapper (a wrapper split into modules
  shares its own parts). `importlib.import_module("pkg.x")` counts as an import. What a layer does
  inside itself (a pure module doing I/O) is `code_rules.py`'s.
- **G9:** notebook cells with `def`, `class`, `lambda`, loops, comprehensions, `raise`, imports outside the
  public API (a private module or name of the package included), the standard library and the display
  helpers, numerical calls, or more than 15 code lines; CLI commands of more than 25 statements or with
  definitions, loops or numerical calls, and their modules' forbidden imports. A cell is named by its
  `# @title` (or `#@title`); two cells with one title are a finding. A `%%bash` or `%%writefile` cell is not
  Python and is not read. A method call on a result (`table.groupby(...).mean()`) cannot be resolved without
  types and is left to review.
- **G9 (register):** every notebook is run or excluded with a `why`; `notebooks.py` runs them.
- **G10:** each shipped route has its register row and a test; each declared refusal is reached by a test on
  every route that applies it (the test, or a helper of its file, uses the route's callable as a bare name or
  an attribute of the package: `subprocess.run` does not reach a route called `run`); a test the register
  names exists. With `--test-report`, each passed.

What the gates do not catch is in ADR 0014 S7: two formulas that compute one quantity with different
primitives. Review still checks new math against the register.
