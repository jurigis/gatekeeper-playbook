# OpenSpec with gate-run [new]

Use OpenSpec to keep a versioned description of the behavior a project promises. The usual
`gate-run` entry point covers the whole change, from the proposed scenarios through review and
handover. An archived spec lets a fresh session discover which promises a later feature must preserve.

## Agree on setup

For a new project, include OpenSpec in the stack recommendation. Explain the extra Node.js
development dependency, the project files below and the option to decline. Wait for the stack
and tooling decision before writing files or installing dependencies. Record the choice in the
target project's rules. If declined, the normal brief, tests and reviews suffice.

For an existing project, first inspect the project rules, the current specs, open changes,
installed tooling and CI. Report the findings in chat and preserve the working tree. When the
owner chooses adoption, start with the capability being changed. Resume an existing change when
it covers that work. Keep an established schema, package manager, locked version and working
invocation. Treat an upgrade or a migration as a separate decision.

### Install and lock the development tool

For a new npm-based setup, use `@fission-ai/openspec@2.1.1` and Node.js 22.20.0 or newer.
In an npm application, run `npm install --save-dev --save-exact @fission-ai/openspec@2.1.1`
in its package root. For a non-Node application, create `tooling/openspec/package.json` with
`{"name":"project-openspec-tools","private":true}`, then run from the repository root:

```sh
npm install --prefix tooling/openspec --save-dev --save-exact @fission-ai/openspec@2.1.1
node tooling/openspec/node_modules/@fission-ai/openspec/bin/openspec.js init --tools none
```

With a root npm installation, use `node node_modules/@fission-ai/openspec/bin/openspec.js`
for the same initialization. Run all OpenSpec commands from the **project root**, including
when the tool has its own subdirectory. The remaining examples use `openspec` for this local
executable. The `--tools none` setup creates the spec workspace without adding a second set
of assistant commands. Commit the package manifest, lockfile and project specs. Ignore
`node_modules/`. Restore the locked dev dependencies locally and in CI using
`npm ci --include=dev` with the same prefix used at install time.

## Work on a change

| Situation | Action |
|---|---|
| Observable behavior is added, changed or removed, even in a small diff | Read the affected spec under `openspec/specs/`. Create or resume a change under `openspec/changes/`. Write the intended behavior and concrete scenarios before implementation. |
| A bug violates an existing scenario | Reference the scenario, reproduce the failure, then fix and run the regression test. The accepted spec already describes the outcome. |
| A legacy behavior is ambiguous | Record what you observed and ask which behavior is wanted. Write the agreed scenario. |
| An internal refactor or an editorial correction preserves behavior | Use the usual size-appropriate Gatekeeper flow. Run the enabled project checks. |

For example, start a change for a line counter that will accept `-` as standard input:

```sh
node tooling/openspec/node_modules/@fission-ai/openspec/bin/openspec.js new change add-stdin
```

Follow the project's schema to fill the proposal, spec delta, design and
tasks. An acceptance scenario might say: given `one`, a blank line and `two` on standard input,
running the counter with `-` prints `2`. Reference the existing file-input scenario so both
paths are tested. A second session can start from the accepted spec and this active delta.

When introducing a capability, put a short, meaningful `## Purpose` section above
`## ADDED Requirements` in its first delta. OpenSpec uses it when creating the accepted spec.
Without it, 2.1.1 can archive successfully with a placeholder purpose that then fails strict validation.

| Information | Where it belongs |
|---|---|
| Accepted product behavior | `openspec/specs/<capability>/spec.md` |
| Proposed behavior, change design and tasks | The active OpenSpec change. Link existing contracts and ADRs from its design. |
| Milestone scope, architecture contracts and decisions | The project's roadmap, architecture document and decision log respectively. |
| Implementation brief and handover | Reference the change, exact scenario headings and relevant tasks. The handover names the next step. |

## Verify, review and archive

1. In enabled npm projects, copy [the validator wrapper](../templates/scripts/check_openspec.py) to
   `scripts/check_openspec.py`. Add `python scripts/check_openspec.py --tool-dir tooling/openspec`
   to the project's existing gate command (omit the argument for a root installation). An existing
   project with a different package layout can adapt the wrapper's launcher to its locked CLI.
   Keep the exit-code and JSON checks: the CLI can return success for an empty workspace. Require a
   nonempty list of items with `valid: true` on each one. Test the adapted gate on a broken spec.
   The wrapper runs `openspec validate --all --strict --no-interactive --json`. Missing tooling,
   invalid specs and a run that checked zero items fail the gate. Include the first agreed change or
   baseline spec when enabling it. Projects that decline OpenSpec omit the step and its dependencies.
2. Run the behavior tests. In review, name each changed scenario, its test or manual procedure and
   the observed result. Spec validation checks structure. A valid spec can still describe behavior
   the code fails to deliver. Missing proof is an open review finding.
3. After the tasks are complete, checks pass, review findings are resolved and the project's
   required approval is in hand, the lead runs `openspec archive add-stdin --yes`, substituting
   the actual change ID. Inspect the resulting diff in `openspec/specs/` and the archive, then rerun
   the full gate before committing. If archival fails, inspect the change and spec state before
   retrying. Record any interrupted step in the handover.

For the example change with a separate tooling directory, run these from the project root:

```sh
node tooling/openspec/node_modules/@fission-ai/openspec/bin/openspec.js archive add-stdin --yes
git diff
python scripts/check.py
```

Inspect newly created spec and archive files listed by `git status --short` as well.

The commands target [OpenSpec 2.1.1](https://github.com/Fission-AI/OpenSpec/releases/tag/v2.1.1).
See the [CLI reference](https://github.com/Fission-AI/OpenSpec/blob/v2.1.1/docs/cli.md) and
[runtime requirements](https://github.com/Fission-AI/OpenSpec/blob/v2.1.1/package.json).
