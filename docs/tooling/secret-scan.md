# Tooling: secret scan, all stacks [new]

Part of the [tooling by stack](../08-tooling-by-stack.md) mapping. Read its "Rules for every stack" first. Status values: *verified in Docker* = run against a sample project with planted problems (gate non-zero on the problem, zero on the clean tree; metric a single number; wired through `scripts/check.py` and `scripts/ratchet.py`); *not executed* = written from tool documentation, check before relying on it.



Tool: gitleaks 8.30.1 (image `zricethezav/gitleaks:v8.30.1`, digest sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f). Stack independent: scans text, so it is the same gate for Python, Node, Java and so on. Status: verified in Docker on a git repo and on a plain directory; secret planted in `config_secret.py` (AWS-style key `AKIA...` plus a 40-char secret on the next line, both fake; the AWS documentation key `AKIAIOSFODNN7EXAMPLE` was avoided because gitleaks allowlists "EXAMPLE" keys).

Results (exit codes seen):

| Mode | Command | Clean tree | Planted secret |
|---|---|---|---|
| git history (commits) | `gitleaks git /repo --no-banner --redact` | 0 ("no leaks found") | 1 ("leaks found: 2") |
| working tree, no git | `gitleaks dir /repo --no-banner --redact` | 0 | 1 (2 findings) |
| legacy form | `gitleaks detect --no-git --source /repo --no-banner --redact` | 0 | 1 (2 findings) |
| pre-commit (staged) | `gitleaks git --staged --no-banner --redact` | not run | 1 |

- Metric (finding count, lower is better): `gitleaks git --no-banner --redact --exit-code 0 --report-format json --report-path - 2>/dev/null | python -c "import json,sys;print(len(json.load(sys.stdin)))"`. `--report-path -` writes the JSON to stdout, log lines go to stderr, `--exit-code 0` stops the metric command itself from failing. Clean tree prints `0` (report is `[]`), planted prints `2` (rules `aws-access-token` and `generic-api-key` each fired once). Verified through ratchet.py: baseline 0, planted 0 -> 2 `WORSE` (exit 1). **[new]** This metric also prints `0` when gitleaks scanned 0 commits (see "Pitfalls"); trust it only behind the wrapper's commit-count check.
- Docker form: `docker run --rm -v "$(pwd -W):/repo" zricethezav/gitleaks:v8.30.1 git /repo --no-banner --redact` (Git Bash: prefix `MSYS_NO_PATHCONV=1`; Linux: `-v "$PWD:/repo"`). No "dubious ownership" problem occurred with the bind mount. For the metric in Docker pipe the container's stdout into `python -c ...` (omit `-t`).
- Gotchas:
  - `git` mode scans COMMITS only: an uncommitted file with a secret gave exit 0 (seen). Use `gitleaks dir .` (working tree incl. untracked files) and/or `gitleaks git --staged` in a pre-commit hook, and `gitleaks git` in CI. The gate step in check.py above uses `git`; add `gitleaks dir . --no-banner --redact` as a local pre-merge step if agents work with uncommitted files.
  - A secret deleted in a later commit is still found by `git` mode (exit 1, 2 findings) and no longer by `dir` mode (exit 0): history needs rotating the key, not just deleting the file.
  - The template's `gitleaks detect --no-banner` still works but `detect` is deprecated in favour of `git` / `dir` (8.19+); `detect --no-git` equals `dir`.
  - Allowlist (verified, both variants turned a failing tree into "no leaks found", exit 0). A path allowlist in `.gitleaks.toml` at the repo root is picked up automatically, in every mode. **[new]** For a gate, do not use that name: give the file another name (e.g. `.gitleaks-worktree.toml`) and pass it with `--config` to `dir` only, so the `git` history scan keeps the defaults (see "Pitfalls" below). Content:

    ```toml
    [extend]
    useDefault = true

    [allowlist]
    description = "fake keys in test fixtures"
    paths = ['''config_secret\.py$''']
    ```

    Inline: append `# gitleaks:allow` to the line. Known false positives can also go into a `.gitleaksignore` file (one fingerprint per line, taken from the report); not tested here. Prefer an allowlist with a description over deleting the gate; a scan against fixtures should use obviously fake keys that are not on gitleaks' own allowlist. **[new]** But see "Pitfalls" below: both files and the inline marker are also ways to hide findings silently.
  - Use `--redact` in CI logs so findings do not print the secret. Reports (`--report-path file.json`) contain the match unless `--redact` is set; do not commit them.
  - `dir` mode scans the whole directory and **does not honour `.gitignore`** **[new]** (seen with 8.30.1: a gitignored local `.env` is scanned); point it at the project root only and allowlist vendored/build directories (`node_modules`, `.venv`) in a `dir`-only config (see below) to keep it fast. Not tested with a large tree.

## Pitfalls: a green scan that checked nothing [new]

Seen in a real project while building a gate wrapper around gitleaks 8.30.1 (Docker Desktop on Windows, Linux containers). Observed while building the wrapper, not part of a dirty-tree fixture run ([08, rules 9 and 10](../08-tooling-by-stack.md#rules-for-every-stack)).

- **`git` mode can scan 0 commits and still exit 0** ("0 commits scanned", "no leaks found"): when the container cannot read the history, e.g. in a git worktree whose `.git` is a file pointing outside the mount, with a wrong mount, or with "dubious ownership". A shallow clone gives a truncated history that looks complete. Gate: parse the `N commits scanned` line and compare it with a count computed on the host; fail on a shallow clone (`git rev-parse --is-shallow-repository`). gitleaks only counts commits with at least one text hunk in `git log -p -U0 --full-history --all --diff-filter=tuxdb` (the command it runs, seen with `--log-level trace`): merges, empty, binary-only, deletion-only, rename-only and mode-only commits are not counted, so a plain `git rev-list --all --count` turns red after the first merge. Count the same way on the host.
- **Auto-loaded files**: `.gitleaks.toml` in the scanned root and `.gitleaksignore` are loaded without any flag, in every mode. A path allowlist in `.gitleaks.toml` that is meant for the working tree (e.g. the local `.env`) then also hides a committed `.env` from the `git` history scan. Gate: give the working-tree config another name and pass it with `--config` to `dir` only; run `git` with the defaults; fail if a `.gitleaks.toml` or `.gitleaksignore` exists anywhere in the working tree.
- **Inline `gitleaks:allow`** hides a line from the scan. Gate: pass `--ignore-gitleaks-allow`.
- **Working-tree allowlist must not cover tracked files**: allowlist only the root `.env` and the gate output directory, anchored to the mount point (e.g. `'''^/repo/\.env$'''`), and fail if either is tracked by git (`git ls-files --cached -- .env tmp`).
- Fail on any `ERR` or `FTL` log line, not only on the exit code.
- The JSON report contains author name and e-mail of each finding's commit: summarise rule, file and line, then delete it.

Verification method: plant each case (worktree mount, committed `.env` with a root `.gitleaks.toml`, inline `gitleaks:allow`, a `.gitleaksignore`) and expect the gate to be red.
