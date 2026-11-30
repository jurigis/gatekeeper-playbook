# Gatekeeper Playbook

A playbook for working with an AI agent team (Claude Code or Codex) that takes a software change
from an idea to a tested result another session can pick up. The human decides scope, stack and
releases. The lead agent turns those decisions into small changes, runs the project checks, sends
the diff to independent reviewers and brings their findings back for approval.

Every practice is marked **[proven]** (used through milestones in a real project) or **[new]**
(not yet verified there). See [status and gaps](docs/07-status-and-gaps.md) for what is verified
and what is still missing.

## Install as a Claude Code plugin

To try a local checkout for one session, run this from the project you want to work on.
Replace the example path with the absolute path to the checkout containing `.claude-plugin/`.

```sh
claude --plugin-dir "/absolute/path/to/gatekeeper-playbook"
```

Then use the quick starts below. For a local marketplace installation, use
`/plugin marketplace add <absolute-path-to-checkout>` followed by the install command below.

When the marketplace is published on GitHub, you can also install from the repository:

```text
/plugin marketplace add jurigis/gatekeeper-playbook
/plugin install gatekeeper-playbook@gatekeeper-playbook
```

For these examples, choose user scope when Claude asks where to install the plugin. This keeps
installation settings out of your test project. If Claude does not recognize the skill in the
current session, restart Claude Code in the same directory.

This installs the playbook (`docs/`, `templates/`) together with the skill `gate-run`
(`/gatekeeper-playbook:gate-run`), the short executable form of the working method. The skill reads
the playbook from the plugin directory, so no fixed path is needed. The playbook also works
without the skill: point Claude at this folder (`--add-dir`) and use the instructions below.

### Start a new project

In an empty directory, try:

```text
/gatekeeper-playbook:gate-run Build a CLI that counts nonblank lines in a text file. Help me choose a stack before creating files.
```

Claude reviews the brief and any available examples or constraints, then asks about gaps that could
change the first milestone. By the time it asks you to choose a stack, you should have
testable criteria, a recommendation and one alternative, and an explanation of which project modules
and checks apply. The recommendation includes OpenSpec
for versioned behavior specs. You can decline it at this point. The directory should still be empty.
After you choose, ask it to implement the first slice. For example, a file containing `one`, an empty line and `two` should
produce a count of `2`. Ask for the test result and where the next session should resume.

### Bring an existing project

In a repository with code and project instructions, try:

```text
/gatekeeper-playbook:gate-run Assess this repository for adoption. Give me the baseline in chat and wait for my choice before editing files.
```

The baseline should identify the actual stack, applicable rules and conventions, relevant business
and release workflows, and existing checks. It should cite the sources for material findings,
report check results or explain what could not run, and propose a first change and the modules it
needs. Expect targeted questions if a gap or conflict affects that proposal. Compare `git status --short`
before and after the assessment: it should match. Once you approve the direction, try a small
correction. The lead can make a low-risk edit, inspect the diff and run the project checks.
If the project already uses OpenSpec, the assessment reads its accepted specs and active changes.
See the [adoption guide](docs/05-existing-project.md) and the
[OpenSpec workflow](docs/10-openspec.md).

### Upgrade an adopted project

Update the plugin and start a fresh session first, so the loaded skill matches the target.
Then ask `gate-run` to assess a playbook upgrade to a selected upstream commit or tag. It compares the
project's working files with their recorded bases and the target templates, then presents changes
for approval. The [upgrade guide](docs/11-upgrading.md) covers older projects without a manifest
and a shell workflow for either host.

### Verification status

Plugin installation from a local marketplace copy was checked on Windows with Claude Code 2.1.330
(`claude plugin list --json` lists `gatekeeper-playbook@gatekeeper-playbook` as enabled). The
OpenSpec workflow was exercised end to end with the line-counter example above in two fresh Claude
Code sessions on Windows: a new project with stack choice and OpenSpec opt-out, then a second
change started from the repository alone. Linux, macOS and real Codex clients are not yet verified.

## Use with Codex [new]

Export a self-contained skill with `python -B scripts/package_codex.py --out-dir tmp/codex/gate-run`,
then copy that entire `gate-run` folder to the target repo's `.agents/skills/`. Invoke `$gate-run`.
The root `plugin.json` also provides a portable plugin entry point; `.codex-plugin/` is optional.
See [host setup and limitations](docs/09-host-adapters.md) for plugin installation, shared project rules,
agent adapters and verification status. Codex client installation has not yet been exercised end to end.

## Structure

| File | Content |
|---|---|
| [docs/01-principles.md](docs/01-principles.md) | The 12 core principles, each with rationale and verification method |
| [docs/02-working-method.md](docs/02-working-method.md) | Lead and agents, phases, reviews, model choice, handover |
| [docs/03-engineering-standards.md](docs/03-engineering-standards.md) | Architecture, modules, interfaces, naming, refactoring, error handling, fallbacks, performance, tests, security; every rule with a verification method (gate) |
| [docs/04-new-project.md](docs/04-new-project.md) | Starting a project from scratch |
| [docs/05-existing-project.md](docs/05-existing-project.md) | Aligning an existing project step by step |
| [docs/06-project-types.md](docs/06-project-types.md) | What applies or is dropped depending on the project type (UI, API, library, CLI/data, content) |
| [docs/08-tooling-by-stack.md](docs/08-tooling-by-stack.md) | Which tool covers which gate for Node/TypeScript, Python, Java/Kotlin and Go: commands, ratchet metrics, config snippets, Docker patterns ([docs/tooling/](docs/tooling/)) |
| [docs/07-status-and-gaps.md](docs/07-status-and-gaps.md) | What is proven, what is new, what is still missing; how the playbook is maintained |
| [templates/](templates/) | Templates: `CLAUDE.md`, project documents, agent roles, briefs |
| [docs/09-host-adapters.md](docs/09-host-adapters.md) | Claude/Codex installation, shared rules and roles, permissions and current limits |
| [docs/10-openspec.md](docs/10-openspec.md) | OpenSpec setup, versioned behavior, executable checks and archive workflow |
| [docs/11-upgrading.md](docs/11-upgrading.md) | Adopted file provenance, read-only upgrade assessment and legacy base recovery |

## Two levels, do not mix

1. **Mandatory core** (always): principles, phases, reviews, documents as memory, gates.
2. **Modules per project type** (only what fits): UI checks, server security, content checks, etc.
   Without a user interface, the UX role, phone screen sizes and update test are dropped; the rest stays.

## Instructions for the assistant (how the playbook is used)

If the user says "align this project with `<path to gatekeeper-playbook>`"
or "start a new project using the playbook", then in this order:

1. Read this README, [docs/01-principles.md](docs/01-principles.md) and
   [docs/06-project-types.md](docs/06-project-types.md). Determine whether the workspace is empty,
   an existing project, or an ordinary change; do not infer the stack or architecture from a rough goal.
2. Before changing files, make the next step visible in the conversation. For **every new feature**, state
   the goal, testable acceptance criteria, affected areas and a concise implementation plan. Ask about
   unresolved choices that materially affect architecture, data, interfaces, security/privacy or the stack.
   Small, reversible implementation details can use a stated default. A planning tool or special client
   mode is optional; use normal conversation when unavailable.
3. **Empty workspace / new project:** follow [docs/04-new-project.md](docs/04-new-project.md);
   review available sources and clarify material gaps before proposing a stack, one alternative
   with trade-offs, applicable project modules and the OpenSpec choice. Wait for the human's
   decision before creating project files or installing dependencies.
   **Existing project:** follow [docs/05-existing-project.md](docs/05-existing-project.md), phase A
   (read-only discovery and assessment). Gather project rules, conventions and relevant business and
   operational context from available sources. Ask only about gaps and conflicts that could affect
   adoption or the first change. Report the actual stack and architecture separately from any proposed
   target and wait for approval before adoption changes. For later features, preserve established
   decisions unless a material change is proposed and accepted.
4. **Bugfix:** reproduce and identify the cause before changing code. A small, unambiguous bugfix may
   proceed directly after expected vs actual behaviour is clear; plan wider or structural fixes first.
5. Copy templates from [templates/](templates/) into the target project (target locations and placeholders:
   [templates/README.md](templates/README.md)) and adapt them. **Delete** sections and roles that do
   not fit. At the end, search the target project for `{{`: nothing may be left. Newly created
   agent files may only be loaded after restarting the session: if so, suggest a restart.
6. Do not copy the rules from [docs/03-engineering-standards.md](docs/03-engineering-standards.md);
   set them up in the target project as **gates** (lint rule, test, script with a number).
   Choose suitable tools per language (examples in 03/05). A rule without a verification method counts as not
   introduced; rules covered only by a reviewer are **weak gates** and are named as such in the report.
7. Decide nothing that the user must decide (stack, scope, legal matters,
   money, public names): present it as "proposal/open" and **wait for confirmation**. Only for
   minor matters, state default values and carry on.
8. Report the result: what is set up, which gates are green/red, what is deliberately missing.
   Then wait for approval. Commit only on request (or per the project rule).

Note: the playbook must be accessible to the current host. With Claude use `--add-dir` if necessary;
with Codex install the complete skill bundle or plugin as described above.
Record copied template bases in the target project's [adoption manifest](docs/11-upgrading.md).
Project thresholds and gate types are recorded in the adapted project files.

## Maintenance

Repository checks: `python -B scripts/check.py` (Python 3.12+, Git and Claude Code CLI).
The same command runs in GitHub Actions on Linux and Windows. See [CONTRIBUTING.md](CONTRIBUTING.md)
for coverage and limitations; the target-project gate template remains in `templates/scripts/check.py`.

If a mistake recurs or a gap shows up, first adapt the target project
(`docs/lessons.md`) and then, if the insight is general, this playbook
(see [docs/07-status-and-gaps.md](docs/07-status-and-gaps.md), "Maintenance of the playbook").
