# Tooling: Python [new]

Part of the [tooling by stack](../08-tooling-by-stack.md) mapping. Read its "Rules for every stack" first. Status values: *verified in Docker* = run against a sample project with planted problems (gate non-zero on the problem, zero on the clean tree; metric a single number; wired through `scripts/check.py` and `scripts/ratchet.py`); *not executed* = written from tool documentation, check before relying on it.

All commands below were run in `python:3.12-slim` against a small sample project (`src/demo/core` + `src/demo/shell`, `pyproject.toml`, 3 tests, `requirements.txt`) and against copies with ONE planted problem each. For every row: the gate exited non-zero on the planted problem and 0 on the clean tree; the metric printed one clean number on both; the metric also worked through `ratchet.py` (init / check ok / WORSE / tighten) and the gate through `check.py` (clean: "all gates passed", exit 0; each planted problem: exit 1 with the matching step FAILED).

Pinned versions used: ruff 0.17.6, mypy 2.4.1, pytest 9.2.0, pytest-cov 7.1.0, coverage 7.17.4, import-linter 2.17, radon 6.0.1, xenon 0.9.3, vulture 2.16, pylint 4.1.4, pip-audit 2.10.1, pip-licenses 5.5.5, jscpd 4.0.5 (Node 20), gitleaks 8.30.1.

## Gate table

Metric commands assume a POSIX shell (Git Bash, Linux, CI) because they use `grep` and `;`. Planted value in the last column is what the metric printed on the broken copy (clean tree = 0, except coverage = 100).

| Gate | Tool (pinned) | Gate command (non-zero = fail) | Metric command (prints one number) | Status |
|---|---|---|---|---|
| Format | ruff 0.17.6 | `ruff format --check .` | `ruff format --check --output-format concise . 2>&1 \| grep -c unformatted` (1 on planted) | verified in Docker, python 3.12 |
| Lint | ruff 0.17.6 | `ruff check .` | `ruff check . --output-format json \| python -c "import json,sys;print(len(json.load(sys.stdin)))"` (2 on planted) | verified in Docker, python 3.12 |
| Types | mypy 2.4.1 (strict) | `mypy` | `mypy \| grep -c ': error:'` (1 on planted) | verified in Docker, python 3.12 |
| Tests + coverage | pytest 9.2.0, pytest-cov 7.1.0, coverage 7.17.4 | `pytest -q --cov` (with `fail_under = 80` in pyproject; exit 1 on failing test and on coverage < 80, both seen) | `coverage run -m pytest -q >/dev/null 2>&1; coverage report --format=total` (better = higher; 100 clean, 20 with an untested module) | verified in Docker, python 3.12 |
| Import boundaries and cycles | import-linter 2.17 | `lint-imports` | `lint-imports \| grep '^Contracts:'` (prints "Contracts: 1 kept, 1 broken."; last number = broken contracts) | verified in Docker, python 3.12 |
| Complexity | ruff 0.17.6 (C901, max-complexity 10) | `ruff check --select C901 .` (also part of plain `ruff check .`) | `ruff check --select C901 . --output-format json \| python -c "import json,sys;print(len(json.load(sys.stdin)))"` (1 on planted) | verified in Docker, python 3.12 |
| Complexity (alternative) | radon 6.0.1 / xenon 0.9.3 | `xenon --max-absolute B src` | `radon cc src -n C -s \| grep -cE ' - [C-F] '` (1 on planted) | verified in Docker, python 3.12 |
| Duplicates (Python only) | pylint 4.1.4 (R0801 only) | `pylint --disable=all --enable=duplicate-code --min-similarity-lines=6 src` (exit 8 on planted) | `pylint --disable=all --enable=duplicate-code --min-similarity-lines=6 src \| grep -c R0801` (1 on planted) | verified in Docker, python 3.12 |
| Duplicates (any language) | jscpd 4.0.5 (Node 20) | `npx --yes jscpd@4.0.5 src --min-lines 6 --min-tokens 30 --threshold 0 --silent` (exit 1 on planted) | `npx --yes jscpd@4.0.5 src --min-lines 6 --min-tokens 30 --silent --reporters json --output tmp/jscpd >/dev/null 2>&1; node -p "require('./tmp/jscpd/jscpd-report.json').statistics.total.clones"` (1 on planted) | verified in Docker (node:20), also through ratchet.py |
| Unused code | vulture 2.16 | `vulture src tests` (exit 3 on planted) | `vulture src tests \| grep -c .` (1 on planted) | verified in Docker, python 3.12 |
| Dependency audit | pip-audit 2.10.1 | `pip-audit -r requirements.txt --no-deps --disable-pip` (exit 1 on vulnerable pin; needs network) | `pip-audit -r requirements.txt --no-deps --disable-pip -f json 2>/dev/null \| python -c "import json,sys;print(sum(len(d['vulns']) for d in json.load(sys.stdin)['dependencies']))"` (10 for requests==2.19.0) | verified in Docker, python 3.12 |
| Secret scan | gitleaks 8.30.1 | see [secret-scan.md](secret-scan.md) | see that file | verified in Docker (zricethezav/gitleaks:v8.30.1) |
| Licence check (optional) | pip-licenses 5.5.5 | `pip-licenses --partial-match --allow-only="MIT;BSD;Apache;ISC;PSF"` (exit 0 for jinja2+markupsafe, exit 1 with `--allow-only="MIT;Apache"`) | `pip-licenses --format=csv --no-prefix \| tail -n +2 \| grep -vcE "BSD\|MIT"` (0; command run, not wired through ratchet.py) | gate verified in Docker, python 3.12; metric: run once, not tested through ratchet.py |
| Types (alternative) | pyright | not run | not run | not executed: mypy chosen; pyright needs Node, not tried |

The planted problems and what each gate saw: formatting violation (format), unused import + unused variable (lint, 2 findings), `return int` in a `-> str` function (types), failing test, `core` importing `shell` (boundary contract broken), `helpers <-> cli` import cycle (layers contract broken; also breaks pytest collection with ImportError), two copies of a 26-line block (R0801 / jscpd clone), unused function (vulture), 16-branch function (C901 16 > 10), `requests==2.19.0` (10 vulnerabilities), AWS-style key (gitleaks, 2 findings).

## Ready-to-paste blocks

For `scripts/check.py` (order: cheap first; `ratchet` after the tools it depends on):

```python
STEPS = [
    {"name": "format",  "command": "ruff format --check .", "quick": True},
    {"name": "lint",    "command": "ruff check .", "quick": True},
    {"name": "types",   "command": "mypy", "quick": True},
    {"name": "arch",    "command": "lint-imports", "quick": True},
    {"name": "dead",    "command": "vulture src tests", "quick": True},
    {"name": "dup",     "command": "pylint --disable=all --enable=duplicate-code --min-similarity-lines=6 src", "quick": True},
    {"name": "test",    "command": "pytest -q --cov", "quick": True},
    {"name": "ratchet", "command": "python scripts/ratchet.py check"},
    {"name": "secrets", "command": "gitleaks git --no-banner --redact"},
    {"name": "audit",   "command": "pip-audit -r requirements.txt --no-deps --disable-pip"},
]
```

For `scripts/ratchet.py` (note the triple-quoted strings: the shell command contains both quote types, and the outer shell quotes are double):

```python
METRICS = [
    {"name": "lint_findings", "command": '''ruff check . --output-format json | python -c "import json,sys;print(len(json.load(sys.stdin)))"'''},
    {"name": "complexity_over_10", "command": '''ruff check --select C901 . --output-format json | python -c "import json,sys;print(len(json.load(sys.stdin)))"'''},
    {"name": "type_errors", "command": "mypy | grep -c ': error:'"},
    {"name": "import_contracts_broken", "command": "lint-imports | grep '^Contracts:'"},
    {"name": "dead_code_items", "command": "vulture src tests | grep -c ."},
    {"name": "duplicate_blocks", "command": "pylint --disable=all --enable=duplicate-code --min-similarity-lines=6 src | grep -c R0801"},
    {"name": "coverage_pct", "command": "coverage run -m pytest -q >/dev/null 2>&1; coverage report --format=total", "better": "higher"},
    {"name": "vulnerabilities", "command": '''pip-audit -r requirements.txt --no-deps --disable-pip -f json 2>/dev/null | python -c "import json,sys;print(sum(len(d['vulns']) for d in json.load(sys.stdin)['dependencies']))"'''},
    {"name": "secret_findings", "command": '''gitleaks git --no-banner --redact --exit-code 0 --report-format json --report-path - 2>/dev/null | python -c "import json,sys;print(len(json.load(sys.stdin)))"'''},
]
```

Verified end to end with exactly these two blocks patched into the templates: `ratchet.py init` froze 9 metrics, `check` printed `ok` on the clean tree and exit 0; each planted problem turned its own metric to `WORSE` (exit 1) (lint 0 -> 2, complexity 0 -> 1, types 0 -> 1, contracts 0 -> 1, dead code 0 -> 1, duplicates 0 -> 1, coverage 100 -> 94..80 as a side effect of planted untested files, vulnerabilities 0 -> 10, secrets 0 -> 2); a failing test alone left every metric `ok` (the test gate catches it, as intended). Tighten flow: baseline lint 2, fixed to 0 -> `check` printed `better ... run 'tighten'`, `tighten` wrote 0, re-planting gave `WORSE` exit 1, and `tighten` refused ("refusing to tighten while worse", exit 1).

## Gotchas

- Metrics that print "all good" text instead of a number would make ratchet.py fail or, worse, read a wrong number. Seen: `ruff check` prints "All checks passed!" on a clean tree (no number), and `mypy` prints "Success: no issues found in 7 source files" (the last number would be 7, the file count). Hence the JSON length for ruff and `grep -c ': error:'` for mypy. Always run the metric on the clean tree and check it prints 0.
- `lint-imports` prints the broken-contract details AFTER the `Contracts: ...` summary line, so its last line is not the count; the `grep '^Contracts:'` makes the summary line the last line. The same command on a clean tree prints "Contracts: 2 kept, 0 broken." (last number 0). A non-zero exit of the metric command is fine for ratchet.py as long as it prints a line.
- `ruff` also lints and formats `scripts/` (the check.py/ratchet.py templates). Exclude them or they inflate the baseline (26 findings seen) and fail `ruff format --check`:

  ```toml
  [tool.ruff]
  line-length = 100
  src = ["src", "tests"]
  extend-exclude = ["scripts"]

  [tool.ruff.lint]
  select = ["E", "F", "W", "I", "B", "C90"]   # C90 turns on C901 (complexity)

  [tool.ruff.lint.mccabe]
  max-complexity = 10
  ```

  With `C90` selected, C901 findings are also counted in `lint_findings`; the separate `complexity_over_10` metric is a subset of it (a complexity regression trips both). Drop `C90` from `select` if you want them separate.
- mypy strict config used: `[tool.mypy] strict = true`, `files = ["src", "tests"]`, `mypy_path = "src"`. Strict also flags a test such as `assert 1 == 2` ("non-overlapping equality check"), so keep test assertions meaningful.
- import-linter contracts (in `pyproject.toml`; verified). The `forbidden` contract is what "core must not import shell" needs and it also catches indirect imports (core -> x -> shell) by default; `layers` also detects cycles between the listed modules (a lower layer importing a higher one is a violation, which covers `a <-> b` cycles):

  ```toml
  [tool.importlinter]
  root_package = "demo"

  [[tool.importlinter.contracts]]
  name = "core must not import shell"
  type = "forbidden"
  source_modules = ["demo.core"]
  forbidden_modules = ["demo.shell"]

  [[tool.importlinter.contracts]]
  name = "no import cycles among shell modules"
  type = "layers"
  layers = ["demo.shell.cli", "demo.shell.helpers"]
  ```

  The package must be importable (`pip install -e .` first; do this in CI too). A standalone `.importlinter` file with the same content under `[importlinter]` / `[importlinter:contract:id]` also works (INI syntax); not tested here, pyproject form was.
- pytest/coverage config used: `[tool.pytest.ini_options] pythonpath = ["src"]`, `[tool.coverage.run] source = ["src/demo"]`, `branch = true`, `[tool.coverage.report] fail_under = 80`. `coverage report` exits 2 below `fail_under` but still prints the total, so the metric still works. `--format=total` prints a rounded integer (use `precision = 2` in `[tool.coverage.report]` for decimals; the ratchet regex handles them).
- vulture: scan `src tests`, not only `src`, otherwise everything used only by tests is reported (clean tree gave false positives until tests were included). Use `--min-confidence 80` or a whitelist file for framework hooks. Unused module-level variables and unused arguments are reported too, so one planted file can produce several items.
- pylint duplicate-code (R0801) works without Node and ignores imports/docstrings by default; it needs a `--min-similarity-lines` (default 4 is noisy). jscpd is language-agnostic (use it in polyglot repos) but needs Node; without `--threshold` it exits 0 even with clones, so the gate needs `--threshold 0` and the metric reads the JSON report.
- pip-audit: needs network; `-r requirements.txt --no-deps --disable-pip` skips building a venv (fast) but requires fully pinned requirements (it warns about hashes on stderr). Without those flags it creates a venv and installs. The vulnerability count of a pinned package grows over time as the advisory DB grows (requests 2.19.0 gave 10 today), so a vulnerability ratchet can go red without a code change; this is intended.
- pip-licenses: `--allow-only` matches the exact licence string, and packages report different strings for the same licence ("BSD License" vs "BSD-3-Clause"); use `--partial-match`. It inspects the current environment (use `--python` to point to the project venv), not requirements.txt, so run it in an env with only the runtime deps installed.
- Shell: `check.py` and `ratchet.py` run every command in a POSIX `sh` (`scripts/gate_shell.py`; Git for Windows `sh.exe` on Windows), so `grep`, `;` and `/dev/null` in the commands above work on Linux, macOS and Windows. The Python verification itself ran in Linux containers.
- Verified only on Linux containers with Python 3.12; a second Python version was not tried.

## Docker invocation pattern

```bash
# image with pinned tools (Dockerfile: FROM python:3.12-slim; RUN pip install --no-cache-dir
#   ruff==0.17.6 mypy==2.4.1 pytest==9.2.0 pytest-cov==7.1.0 coverage==7.17.4 import-linter==2.17 \
#   radon==6.0.1 xenon==0.9.3 vulture==2.16 pylint==4.1.4 pip-licenses==5.5.5 pip-audit==2.10.1)
docker build -q -t pytools .

# run a command in the project (Git Bash on Windows needs MSYS_NO_PATHCONV and pwd -W)
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/work" -w /work pytools \
  sh -c 'pip install -q -e . && python scripts/check.py'
# Linux/macOS: -v "$PWD:/work"
```

For the whole gate in one container also copy the gitleaks binary and Node (`COPY --from=zricethezav/gitleaks:v8.30.1 /usr/bin/gitleaks /usr/local/bin/gitleaks`; `apt-get install -y nodejs npm git`). pip-audit needs network access from the container.
