# 08 – Tooling by stack [new]

Which tool covers which gate, with which command, and which command turns it into a number for the ratchet.
Stacks: [Node / TypeScript](tooling/node-typescript.md), [Python](tooling/python.md),
[Java / Kotlin](tooling/java-kotlin.md), [Go](tooling/go.md), plus the stack-independent
[secret scan](tooling/secret-scan.md).

The tools are **suggestions, not obligations**. The obligation is the gate ([03](03-engineering-standards.md)): a rule
without a verification path counts as not introduced. Swap a tool when a project has a reason; keep the interface:
a gate is a shell command whose exit code decides, a metric is a shell command whose last number on the last output
line is the value ([`templates/scripts/check.py`](../templates/scripts/check.py),
[`templates/scripts/ratchet.py`](../templates/scripts/ratchet.py)).

## How to use

1. Pick the stack file. Copy the `STEPS` block into `scripts/check.py` and the `METRICS` block into
   `scripts/ratchet.py`; delete what does not apply.
2. Install the tools at the pinned versions (or in the Docker image shown in the stack file) and copy the config snippets
   (import rules, lint rules, thresholds). Snippets are starting points; thresholds come from
   [03](03-engineering-standards.md) and are changed per project by ADR.
3. Run `ratchet.py init` on the current tree, commit the baseline ([05](05-existing-project.md), phase B), then call
   `check.py` from CI ([`templates/ci/github-actions-check.yml`](../templates/ci/github-actions-check.yml)).
4. Gates you cannot wire up yet stay in `STEPS` with `"skip": "<reason>"`, so they show up as SKIPPED.
   Any skipped gate makes the run INCOMPLETE (exit 1); remove gates that do not apply from `STEPS`.
5. **Quick profile [new]:** steps marked `"quick": True` form the profile that `check.py --quick` runs for feedback
   while working; it writes `check-quick.log` and is a partial run, not the full gate. Quick = cheap, offline gates
   plus unit tests (format, lint, types, arch, unit tests, docs; ratchet only if all its metrics are cheap); never
   build, e2e, audit, scans or steps that download tools at run time (such as `npx --yes jscpd@...`). Choose the
   marks from measured durations, not from assumptions: run the full gate once and read the seconds per step in the
   `check.log` summary; where a step depends on a cache (npm/npx, Gradle, Maven, Docker images) measure it with a
   cold cache too, since a step that is cheap only when warm is not quick. Name the run and its numbers in the commit
   or ADR that marks the steps. *How to verify:* review checks the marks against those numbers. The optional
   hook [`templates/scripts/pre-commit`](../templates/scripts/pre-commit) runs the quick profile before each commit.
   The quick marks in the stack blocks below are [new]: the Docker verification ran the full step lists, not a
   quick profile.
6. **Preflight [new]:** a step that needs a running service (a Docker daemon for a Docker-wrapped tool, a database
   for integration tests) names it in `"needs"`, and `PREFLIGHT` in `check.py` holds a fast read-only check with a hint
   (for Docker: `docker info >/dev/null`; without the redirect, `docker info` writes about 100 lines of host details
   such as daemon ID, plugin paths and proxy settings into every log, while its error stays on stderr; under
   `GATE_SHELL=cmd` write `>NUL`). Before the first step, `check.py` runs the checks the selected steps need; if one
   fails, no step runs and the run exits 1 with "environment not ready" instead of failing mid-run. *How to verify:*
   T tests in the playbook (failed check runs no step, `--quick` checks only what its steps need).
7. **Scoped quick profile [new], opt-in by ADR:** in a project whose areas have separate gates (for example a
   backend and a frontend plugin), a quick step can declare `"paths"`: globs relative to the git repository root
   (`**` any depth, `*` within one directory), e.g. `"paths": ["backend/**", "pom.xml"]`. `--quick` then runs such a
   step only if a changed file matches; changed files are the working tree, index and untracked files against `HEAD`.
   Steps without `"paths"` always run. Fail-safe: every quick step runs when a changed file
   matches no step's `"paths"` (root build config, CI files, a new top-level folder), when nothing changed or when git
   cannot tell; files under the run's own out dir never count. The log names the scope and lists the steps "not selected (no changed path)". The full run and
   `--only` ignore `"paths"`; the full gate on the final diff is never scoped. Every file a normal iteration touches
   must fall under some step's `"paths"`: the docs step declares the documents (e.g. `["docs/**", "*.md"]`), because
   the handover's "In progress" entry changes during every M/L step and would otherwise turn scoping off. Never use
   `"**"`: it covers every file and removes the fail-safe. List shared inputs (root build file, lock files, shared
   config) under every step they affect, and record the mapping in an ADR with the measured
   durations that justify it (item 5). *How to verify:* T tests in the playbook (a frontend-only diff starts no
   backend step, an unmatched path starts every step, the full run ignores `"paths"`); review checks the mapping
   against the build files (weak gate).

## Overview: gate to tool

| Gate | Node / TypeScript | Python | Java / Kotlin (Gradle; Maven for Java [new]) | Go |
|---|---|---|---|---|
| Format | prettier | ruff format | Spotless (ktlint, google-java-format) | gofmt / goimports |
| Lint | eslint + typescript-eslint | ruff | detekt, Checkstyle, PMD | go vet, golangci-lint |
| Types / compile | tsc `--noEmit` | mypy | kotlinc / javac, warnings as errors | go build |
| Tests + coverage | vitest | pytest + coverage | JUnit 5 + JaCoCo | go test `-cover` |
| Import boundaries, cycles | dependency-cruiser | import-linter | ArchUnit (JUnit test) | depguard (golangci-lint); the compiler rejects cycles |
| Complexity, size | eslint core rules | ruff C901 (alt. radon/xenon) | detekt, PMD | gocyclo |
| Duplicates | jscpd | pylint R0801 or jscpd | jscpd | dupl (golangci-lint) |
| Unused code | knip | vulture | rules inside detekt / PMD | unused (golangci-lint), staticcheck |
| Dependency audit | npm audit | pip-audit | osv-scanner or Trivy on the lockfile (Maven: osv-scanner on a CycloneDX SBOM) | govulncheck |
| Licence check (optional) | license-checker-rseidelsohn | pip-licenses | not executed | go-licenses |
| Build / size budget | esbuild bundle KB | not applicable | jar KB | binary KB |
| Secret scan | gitleaks | gitleaks | gitleaks | gitleaks |

## Rules for every stack

These came out of the verification (see the gotchas in each stack file for the details).

1. **A metric prints exactly one number, and you check it on a clean tree.** Many tools print a success sentence instead
   of a count (`ruff check`: "All checks passed!", `mypy`: "Success: ... 7 source files"). The last number would be wrong.
   Extract from a JSON report or count lines with `grep -c`, and confirm the clean tree prints `0`.
2. **Fail closed.** A crashed or misconfigured tool must make the measurement fail, never read as 0. Accept only the
   exit codes the tool documents (e.g. golangci-lint: 1 = issues, 7 = load error that still prints "0 issues";
   dependency-cruiser exits with the number of violations; `npm audit` exits 1 with valid JSON). Where shell pipes would
   hide an exit code, use a small helper script (Node stack: `scripts/metric.mjs`).
3. **Shell.** The gate and metric commands are POSIX shell. `check.py` and `ratchet.py` run every command through
   `scripts/gate_shell.py`: `/bin/sh` on Linux and macOS, the `sh.exe` of Git for Windows on Windows (override with the env
   var `GATE_SHELL`; `GATE_SHELL=cmd` forces `cmd.exe` for projects with cmd-compatible commands). Without any POSIX shell on
   Windows the scripts warn and fall back to `cmd.exe`, where POSIX commands fail. Write portable POSIX: no GNU-only flags
   (`stat -c`, `sed -r`, `grep -P`, `date -d`), because macOS ships BSD tools. Docker bind-mount paths differ per OS (see below).
   **Windows output encoding [new]:** `check.py` writes step output directly into the log file, so a host Python step
   encodes its output in the Windows code page (e.g. cp1252): non-ASCII text (letters with diacritics, arrows) turns
   into `?` or the step fails with `UnicodeEncodeError`. Prefix host Python step commands with `PYTHONUTF8=1` (e.g.
   `PYTHONUTF8=1 python scripts/check_docs.py`); the prefix needs the POSIX shell, under `GATE_SHELL=cmd` set the
   variable in the environment that starts `check.py` instead. *How to verify:* reproduced once on Windows 11 with
   Python 3.12 and Git for Windows `sh.exe`: a step printing a Romanian letter and an arrow failed without the prefix
   and was logged correctly with it.
4. **Pin exact versions** of tools, toolchain and image, and write them next to the baseline. Counts move when the toolchain
   changes (govulncheck counts standard-library findings per Go version; jar and binary sizes change per compiler).
   Re-freeze the baseline in the same commit as the upgrade.
5. **Network-dependent gates** (dependency audits, vulnerability databases) can turn red without a code change. That is
   intended. Offline they must fail the measurement, not pass.
6. **Do not count twice.** A combined lint total also contains complexity, duplicate and unused findings. Keep either the
   total or the dedicated metrics, or subtract.
7. **Order in `STEPS`:** cheap first, compile before lint, the ratchet after the tools whose numbers it reads, audits last.
8. **Planted-problem check.** When you wire a gate, plant one violation, see it fail, remove it. A gate that never failed
   is not known to work.
9. **[new] Plant on a dirty tree, and run twice.** Gate fixtures must also run on a tree that holds the leftovers of a
   previous full run (build directories, compiled classes, test reports, coverage data, tool caches), and each fixture
   runs the gate twice in a row with the same output directory. A gate verified only on a fresh tree is not verified.
   Reason: incremental builds and caches produce false greens. Seen with Maven: the lint gate compiled a planted warning
   without `-Werror`, then the compile gate found the classes up to date and passed; after the only test was deleted, old
   test reports and coverage data were still there and the test gate passed. Both had passed a first fixture round on fresh
   copies. Typical fix: each gate builds in its own, freshly deleted directory (Maven: [java-kotlin, section 5](tooling/java-kotlin.md#5-maven-java-new)).
   *Verification method:* copy the project per planted problem **including** the output of a previous full gate run, run
   `check.py --only <gate> --out-dir <same dir>` twice; both runs must be red, and the copy without a planted problem (same leftovers) green both times. Record
   it as "verified (planted problems, also with a dirty build directory and twice in a row)".
10. **[new] A gate fails when it checked nothing.** 0 tests run, 0 files analysed, 0 commits scanned, an empty or unread
    SBOM, a coverage check without coverage data, an architecture rule that matched no classes: each of these is red, never
    green. Many tools pass in these cases by default (or skip silently). Make the tool fail (Surefire `failIfNoTests`,
    ArchUnit's default `failOnEmptyShould`) or check the count in a wrapper (files in the jscpd report, `N commits scanned`
    in gitleaks, `found N packages` in osv-scanner, the coverage data file exists). `check.py` already applies this to
    itself: an empty `STEPS` list or a run where every selected step was skipped fails.
    *Verification method:* one planted fixture per "nothing" case (delete all tests, leave only files below the duplicate
    tool's minimum size, mount a repository the scanner cannot read, drop the coverage agent); each must be red.

## Docker as the execution environment

A pinned image per stack gives every agent and every machine the same tool versions ([03](03-engineering-standards.md),
reproducible environment). Each stack file shows a Dockerfile or `docker run` pattern. Common points:

- Git Bash on Windows: set `MSYS_NO_PATHCONV=1` and mount with `-v "$(pwd -W):/work"`; Linux and macOS use `-v "$PWD:/work"`.
- Keep dependency and build caches in named volumes (`node_modules`, Gradle, Go module cache) so runs are fast and Linux
  binaries never land in a Windows tree. Two Gradle containers must not share one cache volume.
- Parallel agents get their own, stable output directory (`check.py --out-dir tmp/gate-<role>`,
  [02, When the gate runs](02-working-method.md#when-the-gate-runs-new)).
- CI installs the stack natively; it calls the same `check.py` ([`templates/ci/`](../templates/ci/github-actions-check.yml)).

## Local gate output and caches [new]

Gate runs leave four classes of local artifacts. Only the first two are cleanup material:

| Class | Examples | Lifecycle |
|---|---|---|
| Per-run build output | heavy sub-directories of an out dir, e.g. `<out-dir>/maven/` ([java-kotlin](tooling/java-kotlin.md)) | disposable once the run's verdict is read |
| Logs and reports | `check.log`, `check-quick.log`, reports in the out dir | small; keep by age |
| Dependency caches | Maven repository volume, npm cache, Gradle and Go module caches | **never** routine cleanup; idle between runs by design. Remove only by an explicit step that names the cost (cold, slow next run, network needed) |
| Inputs that outlive runs | downloaded models, release archives | kept by the project, outside `tmp/gate-*` |

A container runtime's "unused", "dangling" or "reclaimable" is no cleanup criterion: dependency cache
volumes look unused between runs, and the same machine holds other projects' volumes. Never run a global
`docker volume prune` or `docker system prune` as cleanup.

The optional template [`clean_tmp.py`](../templates/scripts/clean_tmp.py) (Python 3.12+, run by hand, not a
gate step) removes the first two classes only: dry run by default, `--apply` deletes. It touches direct
children of `tmp/` named `gate-*`: a heavy sub-directory named with `--heavy` (where the stack file names one, today only Maven; otherwise run without it) after
`--heavy-days` (default 1), the whole directory or loose file after `--dir-days` (default 7). It keeps the
default out dir `tmp/gate`, a run with a file newer than `--fresh-minutes` (default 30, it may be active),
a run with a `.keep` marker or an unreadable subtree, and never follows or deletes symlinks or junctions; each
item is checked again right before removal (a concurrent swap for a link between that check and the deletion is
not prevented). It never calls a container runtime. After a heavy sub-directory is
removed, an `--only` run that reads another gate's build output from that out dir is red until the next full run.
*Verification method:* `scripts/test_clean_tmp.py` (dry run, apply, the age, freshness, marker, link and
unreadable-subtree guards, re-check races with junctions on Windows, symlinks elsewhere, threshold, `--tmp-dir` and
`--heavy` validation, failing deletions); used before in one real project, as the template it
is **[new]**.

## Verification record

Verified on 2026-11-21 in Docker 29.6.1 (Linux containers, Git Bash on Windows as the host). Per stack, a small sample
project with planted problems was built; every gate was run on the clean tree and on one copy per planted problem, every
metric through `ratchet.py` (init, ok, worse, better, tighten, failed measurement) and the gates through `check.py`.
Images and main tools: `node:24` (Node 24.22.3), `python:3.12-slim` (Python 3.12.14), `gradle:8.14-jdk21` (Gradle 8.14.8,
JDK 21.0.13.1), `golang:1.26` (Go 1.26.9); exact tool versions are listed in each stack file. The sample projects are not
part of the playbook.

The scripts themselves (`check.py`, `ratchet.py`, `gate_shell.py`) were tested on native Windows 11 (PowerShell, Windows
Python 3.12.10, Git for Windows `sh.exe`) and on Linux (`python:3.12-slim`) with the same test driver: POSIX syntax (pipes,
`$(...)`, `/dev/null`, env var), ratchet init / ok / worse / tighten / failed measurement, LF-only baseline file, partial
runs, timeout handling, a bad `GATE_SHELL`, and on Windows the `GATE_SHELL=cmd` override and the fallback warning. All
passed. One difference: after a timeout, `sleep` processes started by Git's `sh` survived on Windows (best effort
`taskkill /T`), on Linux none survived. The gate returns and reports the timeout in both cases. macOS and Python 3.8 to 3.11
were not tested. The run log (`<out-dir>/check.log`, 0.6.1) is covered by `scripts/test_gate_templates.py` (output and
order in log and console, timeout, a background process left running) on Windows 11; on Linux only through CI.

**[new]** Maven (Java) was verified later, on 2026-11-21, in a real project instead of a sample project: image
`maven:3.9.16-eclipse-temurin-21` (JDK 21.0.12.1), every planted problem on a dirty tree and twice in a row (rule 9); details
and the not-executed parts in [java-kotlin, section 5](tooling/java-kotlin.md#5-maven-java-new).

**Not verified** (labelled "not executed" in the stack files): OWASP dependency-check (NVD download did not finish), JVM
licence check, Kotlin on Maven, Maven ratchet metrics, the Linux/macOS branch of the Maven Docker helper, pyright, golangci-lint v1 syntax, go-arch-lint, Kotlin duplicate detection, a second version of any
runtime, macOS, a run inside GitHub Actions, and any real, large project. Treat every row as **[new]** until a real project
has used it for a milestone ([07](07-status-and-gaps.md)).
