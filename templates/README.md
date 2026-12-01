# Templates: target locations and placeholders

| Template | Copy to (target project) | Rename / note |
|---|---|---|
| `PROJECT_RULES.md` | `PROJECT_RULES.md` | shared project rules; adapt once for both hosts |
| `CLAUDE.md` | `CLAUDE.md` | Claude entry point; explicitly reads shared rules |
| `AGENTS.md` | `AGENTS.md` | Codex entry point; explicitly reads shared rules |
| `docs/*.md` (roadmap, architecture, handover, backlog, lessons, decisions, glossary, team) | `docs/` | also create empty `docs/handover-archive.md` |
| [Adoption manifest](../docs/11-upgrading.md) | `docs/playbook-adoption.json` | record confirmed upstream bases; omit its rules-table row until the manifest exists |
| (directory, no template) | `docs/plans/` | optional: if the project keeps plans, briefs or review reports as files; moved to `docs/archive/<milestone>/` at consolidation; excluded from link/path checks |
| (directory, no template) | `docs/archive/` | history (superseded decisions, finished plans, done backlog items); created at the first consolidation, searched, never read whole; excluded from link/path checks |
| `docs/it-concept.md` | `docs/it-concept.md` | only if the project type requires or wants an IT concept ([docs/06](../docs/06-project-types.md)); uses `{{...}}` placeholders; delete the matching row and paragraph in `PROJECT_RULES.md` if you skip it |
| `roles/*.md` | `docs/roles/` | shared role criteria; keep only required roles; one implementer per area |
| `agents/*.md` | `.claude/agents/` | Claude adapters: configure name, tools, model and shared role path |
| `codex/agents/*.toml` | `.codex/agents/` | Codex adapters: configure name and shared role path; model inherits unless explicitly set |
| `scripts/ratchet.py` | `scripts/ratchet.py` | quality ratchet: edit the `METRICS` list, run `init` once, call `check` from `{{CHECK_COMMAND}}`; see docs/05 phase B |
| `scripts/gate_shell.py` | `scripts/gate_shell.py` | required by `check.py` and `ratchet.py` (copy all three together): runs commands in a POSIX sh on Linux, macOS and Windows (Git for Windows sh.exe) |
| `scripts/check.py` | `scripts/check.py` | the one gate command (`{{CHECK_COMMAND}}` = `python scripts/check.py`): edit the `STEPS` list, mark unwired gates with `skip`; same call locally and in CI |
| `scripts/pre-commit` | `scripts/hooks/pre-commit` | optional [new] git hook: runs the quick profile (`check.py --quick`) before each commit; install steps in its header |
| `scripts/check_docs.py` | `scripts/check_docs.py` | docs gate (placeholders, links, quoted paths, byte budgets per core doc, ADR checks, lessons length, backlog expiry); add it as step `docs` in `scripts/check.py` |
| `scripts/check_moved.py` | `scripts/check_moved.py` | optional [new] consolidation helper: lists removed document lines not moved verbatim to an archive; scope `MOVE_GLOBS` (default `DOC_GLOBS` of `check_docs.py`) plus `ARCHIVE_GLOBS`; run on the consolidation diff, not a gate step |
| `scripts/clean_tmp.py` | `scripts/clean_tmp.py` | optional [new] cleanup helper, Python 3.12+: dry run lists old gate output under `tmp/gate-*`, `--apply` deletes it; pass a heavy build sub-directory with `--heavy` where the stack file names one (today only `maven`); never touches dependency caches or container volumes; run by hand, not a gate step ([docs/08](../docs/08-tooling-by-stack.md#local-gate-output-and-caches-new)) |
| `scripts/check_openspec.py` | `scripts/check_openspec.py` | for projects using OpenSpec with a local npm installation; enable the matching step in the project check and restore the locked CLI in CI. See the [OpenSpec guide](../docs/10-openspec.md). |
| `ci/github-actions-check.yml` | `.github/workflows/check.yml` | CI: runs `python scripts/check.py` on every push and pull request; set up your stack (see CONFIGURE comments); GitHub Actions only, other CI systems call the same command |
| `briefs.md` | keep in the playbook or copy to `docs/briefs.md` | used by the lead for agent briefs |

Also create (no template): `.gitignore`, `.env.example` (placeholders only), licence if relevant, the baseline file (created by `ratchet.py init`), import-rule config.

Use the entry point and adapters for the selected host, or both when needed. Keep shared role criteria
in `docs/roles/`. For each implementer area, rename its shared role and matching adapters and update
their role paths/names. Remove unused roles from both layers. Preserve existing project instructions
when aligning a project. See [host adapters](../docs/09-host-adapters.md) for installation and permissions.

Gate results: skipped steps make `check.py` incomplete (exit 1), including when every step is skipped.
Remove gates that do not apply from `STEPS`. A successful `--only` or `--quick` (quick profile [new]) run is
labelled partial and is not a full quality gate. Ratchet measurement commands must exit 0 and print a numeric measurement; output
from a failed command is rejected even if it contains a number.

## Placeholders (replace all; then search the target project for `{{`, nothing may remain)

| Placeholder | Meaning |
|---|---|
| `{{PROJECT_NAME}}`, `{{DATE}}` | name, current date |
| `{{CODE_LANGUAGE}}`, `{{DOC_LANGUAGE}}`, `{{COMMIT_LANGUAGE}}` | languages for code/comments, docs, commit messages |
| `{{CHECK_COMMAND}}` | the one gate command (format, lint, types, tests, build, budgets, scans) |
| `{{BUDGET_COMMAND}}`, `{{LINT_COMMAND}}`, `{{BASELINE_FILE}}` | budget script, lint command, ratchet baseline file |
| `{{IMPORT_RULES_TOOL}}`, `{{ARCH_TEST}}` | tool enforcing module boundaries, architecture test (suggestions per stack: [docs/08](../docs/08-tooling-by-stack.md)) |
| `{{area}}`, `{{paths}}` | implementer's area name and directories |
| `{{DOMAIN}}` | domain of the domain reviewer |
| Prose placeholders (`{{One paragraph: ...}}`, `{{If UI: ...}}`) | write the content, or delete the line when it does not apply |
