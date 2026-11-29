# 05 – Aligning an Existing Project

Guiding idea: **No big bang.** First understand and measure, then introduce a ratchet (it never
gets worse), then improve touched areas step by step. Size: L; the human's approval
comes after phase A (assessment), before anything is changed.

Treat an existing but unfamiliar codebase as an adoption, even when the initial request is only a rough
product goal. Phase A reports the actual stack and architecture. Keep any proposed target architecture or
stack change clearly separate, and do not make adoption changes until the human has reviewed the report and
approved the direction. Once aligned, each new feature still gets the concise define-and-plan step in [02](02-working-method.md).

## Phase A: Discover and assess (read only, change nothing)

Deliver the initial report in the conversation and leave the working tree as you found it. Use a separate
output directory for build and test artifacts. Install dependencies only with the human's consent.
After adoption is approved, save the baseline in phase B.

### Discover how the project works [new]

Read existing instructions, specifications, representative code and tests, tooling configuration,
CI and available operational documentation before asking questions. Use examples of real workflows
when available. Capture what matters for the proposed first change:

- Binding project rules and observed coding and development practices, including naming,
  formatting, working agreements, review and merge conventions.
- Users, domain terms, business workflows and expected behavior, including exceptions that affect
  the first change.
- Interfaces and integrations, data handling, environments and infrastructure, and how releases
  are approved, deployed and supported.

Cite the source of material findings in the report. Distinguish confirmed rules from practices
inferred from code or tool configuration. Flag conflicts (for example, a test and an accepted
specification that describe different behavior). Ask the people responsible for development, the
domain or operations about gaps and conflicts that affect adoption or the proposed first change.
For an order processor, ask whether retrying an order can post it twice if the evidence is
inconclusive. Ask who authorizes releases if deployment is documented but approval is unclear.
When the evidence resolves the material questions, presenting the summary for confirmation is enough.

### Summarize the baseline and propose a first change

Include the relevant findings, their sources, and the status of open questions in the report.
Resolve questions that affect the adoption decision or the proposed first change before asking
for approval. Carry other open points forward. Along with the discovery summary, include:

1. **Inventory:** language, stack, structure, size, build/test commands, existing docs, CI, git state.
2. **Gate status quo:** Which gates exist (tests, types, lint, format, build, budgets, scans)? Which run? Which are red? Actually run the commands and record the results.
3. **Measurements (baseline):** test count and coverage, lint warnings, type errors, duplicates, complexity, largest files/functions, cycles, dependencies (outdated, vulnerable), bundle/binary size, startup time.
4. **Architecture status quo:** actual modules and dependency graph (not the desired one). Where is the core, where the shell? Where are cycles, god objects, cross-access, copies?
5. **Risks:** areas without tests, error handling (empty catch, missing timeouts), secrets in the repo/history, personal data, missing fallbacks, migration risk.
6. **Gaps against the playbook:** per principle/standard ([01](01-principles.md), [03](03-engineering-standards.md)) met / partially / missing, with location.
7. **Proposal for what applies:** which project types, modules, roles and checks ([06](06-project-types.md))
   fit the project and why. Propose a small first change that respects the established constraints.

For [OpenSpec](10-openspec.md), inspect the repository's specification practice, existing
`openspec/` configuration, schemas, current specs, active changes and pinned CLI version.
Report what you actually found, including any evidence that the project uses another system.
During assessment leave files, dependencies, tool versions and active changes untouched.
Propose keeping the established setup, adopting OpenSpec for a first change, or continuing with
the existing workflow, and give the reasoning. Wait for the owner's choice before setup or migration.

### Inventory existing agents and roles [new]

List every agent or role definition the project already has, for example in `.claude/agents/`,
`.codex/agents/`, `docs/roles/` or role sections of instruction files. Group them per role, not per
file: a Claude and a Codex adapter pointing to the same role are one entry with two adapters. Record
each role's name, task, criteria and their location, and per adapter its host, tools, model, and
whether it writes files or commits. The reference set is the roles in [06](06-project-types.md),
including those derived from `implementer.md` such as DevOps or content curator. Propose a
classification for each role in the report:

- **Matches a playbook role:** propose keeping its name and project-specific criteria and adding
  the missing shared criteria from `templates/roles/` in phase D.
- **Project-specific:** no counterpart in the reference set, for example a data migration agent;
  propose keeping it and listing it in `docs/team.md` with its purpose in phase D.
- **Redundant:** duplicates another role, or splits one context by type of work
  ([06](06-project-types.md)); propose merging or removing it.

Independently of the class, flag every **conflict** with the shared rules or [09](09-host-adapters.md)
(for example an adapter that commits, a reviewer that edits files, or an adapter for a host the
project does not use) and propose how to resolve it.

Then list the mandatory and type-specific roles from [06](06-project-types.md) that have no agent
yet. Present the resulting team as one table with name, playbook role (or "project-specific"),
hosts and the proposed action. Do not rename, merge, change or remove an agent before the owner
approves the table. *How to verify:* the phase A report contains the table; after phase D,
`docs/team.md` matches the approved table, each row has a shared role file and an adapter for every
host in use, and no adapter exists outside the table (review, weak gate).

Aids (examples per language, read only): `git log --stat`, dependency graph
(`dependency-cruiser`, `madge`, `pydeps`, `go mod graph`), duplicates `jscpd`, complexity
(`eslint` complexity, `radon`, `gocyclo`), unused code (`knip`, `vulture`), `npm audit`/`pip-audit`,
secret scan (`gitleaks`). Tool choice and commands per stack: [08](08-tooling-by-stack.md).

## Note on order

The lead carries out phases B and C itself, because the team only comes into being in phase D; it says so in the report
(deliberate exception to P1). Anyone who wants to can bring phase D forward.

## Phase B: Freeze the baseline and introduce the ratchet

1. Set up **one gate command `check`** that calls everything that already exists (template: `templates/scripts/check.py`). Do **not** force red gates green immediately, instead:
2. **Baseline file** (a single one, e.g. `quality/baseline.json`) with today's numbers. Save the phase A report in `docs/baseline.md` as the readable baseline. Rule: *No measurement may get worse.* New violations fail, old ones are in the baseline.
3. Add missing gates in order of benefit: secret scan, type check/lint, import boundaries for what applies today (even if it is not yet pretty), budget script.
   When adding `check_docs.py`, start its byte budgets at the playbook default, or at the current size only for a larger document, and adapt its ADR format as described in
   [11, "Apply and verify after approval"](11-upgrading.md#apply-and-verify-after-approval).
4. The baseline is **tightened** with every improvement (ratchet only upwards). Template: `templates/scripts/ratchet.py` (`init` freezes, `check` is the gate, `tighten` lowers the baseline and never loosens it).

## Phase C: Establish memory

Record the agreed specification approach in the project rules, linking its decision. If OpenSpec
is already in use, preserve its configuration, version and active changes. If newly adopted,
start with the next agreed behaviour change and validate it with the project's check command.

Record the upstream bases of copied templates in the [adoption manifest](11-upgrading.md).
For a project that previously adopted the playbook, use the guide's upgrade assessment and
legacy base recovery before proposing changes.

Minimal documents first: `PROJECT_RULES.md` plus the appropriate host entry point (merge existing rules;
derive from the actual state, not invented), `docs/handover.md`,
`docs/lessons.md`, `docs/backlog.md` (all debt found lands here, with location). Then
`architecture.md` as the **actual state** and, as a separate section, the **target**, both honest. Record existing decisions
retroactively as ADRs as far as they are known; mark unclear ones as "open".
Keep confirmed rules, environment details and decisions in their corresponding documents. Reference
the established source for business behavior, terminology or operational procedures where available.
If the project type requires an IT concept ([06](06-project-types.md)), write it after `architecture.md` and the retroactive ADRs, from the **actual**
state: where the reason for a past decision is not recorded, write "reason not documented" and ask the owner. Target-state ideas stay "proposal".
From then on it follows the maintenance rule in [02](02-working-method.md).

## Phase D: Set up the team

Roles per [06](06-project-types.md). Order: QA, adversarial, architecture reviewer first; implementers per area;
further reviewers as needed.

Apply the role table approved in phase A [new]. Move all role criteria, shared and project-specific,
to `docs/roles/<name>.md`, including those of project-specific roles; adapters keep only host
settings and the role path ([09](09-host-adapters.md)). Matched roles keep their names. Add the
missing roles, record every row in `docs/team.md`, and rename, merge, change or remove agents only
as approved.

## Phase E: Pay down debt, step by step

1. **Hot spots first:** files with high change frequency **and** high complexity (from `git log`), areas where bugs cluster.
2. **Characterization tests** before the rebuild, then behavior-preserving refactoring ([03](03-engineering-standards.md) §4), separate commits.
3. **Boy scout rule:** whoever touches a module for a feature or bugfix brings it up to standard (limited, planned, separate).
4. **Strangler:** where a module has to be replaced, build the new interface alongside, switch callers over gradually, delete the old one. Every step is deployable.
5. Larger rebuilds (module boundaries, data format, interface break) are separate L tasks with plan, ADR, migration and approval.
6. Keep debt with an expiry date in the backlog; figures in the report (before/after).

## Phase F: Ongoing operation

From now on the normal flow applies ([02](02-working-method.md)). Every report states the baseline change.
Per milestone: cold-start test, check lessons and playbook deviations (ADR).

## What not to do

- "Rewrite the whole project cleanly once".
- Introduce rules nobody checks.
- Run a formatter over the whole repo before the baseline is in place (huge diff, blame destroyed). If necessary, a single, isolated commit with `.git-blame-ignore-revs`.
- Force all gates red at once: teams (and agents) will then bypass them.
- Invent decisions to fill gaps in the docs. Unclear means "open".
