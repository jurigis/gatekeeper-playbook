# 04 – New Project from Scratch

Go through this once, then work normally per milestone ([02](02-working-method.md)). Size: L.
The human decides the key directions; default values are proposed for everything else.

## Step 1: Discover the project context [new]

Start with the brief and any available requirements, examples, existing workflows and binding
organizational rules. Check which sources apply to this project and note where important
constraints come from.

Ask about gaps or conflicting information that could change the stack, project type or first
milestone. Ask the most important questions first, at most about five at a time. Use these topics
as prompts where relevant:

- Problem, users, workflows, business rules, must-haves, exclusions, deadline and budget.
- Target platforms, user and system interfaces, integrations, data storage, and legal and privacy
  constraints.
- Existing assets or legacy systems, available infrastructure, development and release conventions,
  and required languages for the product, documentation and code.

Confirm permission before reusing existing assets or legacy material.

Summarize the evidence and confirmed constraints in the conversation. Flag assumptions and open
questions. If the available information answers the material questions, present the summary for
confirmation with the recommendation. Choose the applicable [project types](06-project-types.md)
and use them to select modules, roles and checks. For a local line-counting CLI, the input format,
standard output and error exit codes matter; server, database and UI checks do not apply.

## Step 2: Propose the stack and direction (human confirms)

One recommended option, one alternative, trade-off in three lines. Include the high-level architecture
needed to explain the choice; do not prematurely design every module. Prefer boring and well maintained.
Explain which modules and checks the first milestone needs and why. Resolve questions that affect
the stack, specification approach or first milestone before asking for approval. Carry other open
points forward.

Reproducible environment (container/lockfile), **one entry command**. **Wait for confirmation before creating
project files or installing dependencies.** The result is recorded as the first entry in `docs/decisions.md`
(the file is created in step 3). This approval gate applies regardless of host or availability of a planning mode.

Include [OpenSpec](10-openspec.md) as the default proposal for recording product behaviour. Explain
what it adds to this project and offer the existing brief-and-test workflow as an opt-out. Confirm
both the stack and the specification choice in conversation before writing files or installing tools.

## Step 3: Write the foundation

Copy from [templates/](../templates/) and adapt:

| File | Purpose |
|---|---|
| `PROJECT_RULES.md`, CLAUDE.md and/or AGENTS.md | Shared rules plus the selected host's entry point |
| `docs/roadmap.md` | Milestones with scope and definition of done, decision log, open questions |
| `docs/architecture.md` | Modules, dependency direction, interfaces, data model, budgets, dependencies |
| `docs/it-concept.md` | Optional or required by project type ([06](06-project-types.md)): the **why** in one connected text (decisions with reasons, rejected alternatives, security/privacy, operations, fallbacks, risks) [new] |
| `docs/handover.md` | Current state for the next session |
| `docs/backlog.md` | Ideas and debt, not decided |
| `docs/lessons.md` | Recurring mistakes, model choice |
| `docs/decisions.md` | **The only** decision log (ADR list); the roadmap only links to it |
| `docs/playbook-adoption.json` | Upstream bases for adopted files, recorded as described in [the upgrade guide](11-upgrading.md) |
| `docs/glossary.md` | Domain terms, one term one name |
| `docs/team.md`, `docs/roles/`, host adapters | Shared roles plus `.claude/agents/` and/or `.codex/agents/`; see [09](09-host-adapters.md) |
| `docs/handover-archive.md` | History of the handover (initially empty) |
| `.gitignore`, `.env.example`, license | no secrets (create yourself, no template) |

Record the specification choice and its reason in the setup decision. If accepted, follow the
[OpenSpec setup](10-openspec.md) for the chosen host and wire its validation into the project
check. If declined, use the brief, acceptance criteria and tests for the walking skeleton.
Record confirmed project rules in `PROJECT_RULES.md`, architecture and environment constraints
in `docs/architecture.md`, and accepted decisions in `docs/decisions.md`. Record expected
behavior through the chosen specification workflow. Link to existing sources where they apply.

If the project type requires an IT concept ([06](06-project-types.md)), write its first version from the confirmed step 2
decision, using [templates/docs/it-concept.md](../templates/docs/it-concept.md); mark everything the human has not confirmed as
"proposal" or "open". From then on it is updated in the same commit only when a change alters structure, security, privacy, operations or fallbacks; decisions are referenced by number and reconciled at consolidation and milestone end ([02](02-working-method.md)).
Numbers, versions and contracts stay in `docs/architecture.md`; decision number, date and decider stay in `docs/decisions.md`.

## Step 4: Set up the team

Copy only the roles the project needs ([06](06-project-types.md)): implementers per area, QA,
adversarial, **architecture reviewer**, depending on the project UX, security, domain. Split implementers
by context, not by type of work ([06](06-project-types.md)). Each role file: task,
shared criteria, host adapter, model selection, "reads `PROJECT_RULES.md` and `docs/lessons.md` first",
"never commits", report format. See [09](09-host-adapters.md); role text alone is not permission enforcement.

## Step 5: Gates and walking skeleton

1. **Gate command `check`** first: format, lint, types, tests, build, budget script, secret scan, audit. Initially with few real steps; report unwired gates as incomplete until they are configured. Tools per stack: [08](08-tooling-by-stack.md). Template: `templates/scripts/check.py` (gates not wired up yet are marked `skip` and shown as SKIPPED; any skipped step makes the run INCOMPLETE with exit 1; an empty step list is rejected; the whole run is written to `<out-dir>/check.log`, the log a report names). Remove gates that do not apply instead of skipping them. Mark cheap gates and unit tests `"quick": True` so `check.py --quick` runs them as the quick profile before reviews ([02, When the gate runs](02-working-method.md#when-the-gate-runs-new)).
2. **Architecture gates immediately:** import rules and architecture test, before the second module exists ([03](03-engineering-standards.md) §1).
3. **Walking skeleton:** the smallest end-to-end slice that builds, runs, is tested and can be deployed (including error path and a fallback, so the pattern is established early).
4. Only then features. No feature before a green skeleton.

## Step 6: Milestones

Per milestone: scope, definition of done, gates, checks, report, **wait for approval**.
Common definition of done: [templates/docs/roadmap.md](../templates/docs/roadmap.md).

## Step 7: Completing the setup

Report to the human: what is in place, which gates are green, open decisions (with recommendation),
next milestone. Cold-start test: can a fresh session continue from `handover.md` alone?

## Typical mistakes at the start

- Fixing stack and structure "in passing", without an ADR.
- "Retrofitting" gates later (then the baseline is already red, see [05](05-existing-project.md)).
- Creating too many roles and documents that are never maintained. Better a few that are accurate.
- Copying numbers or decision metadata into the IT concept (they drift); link to `docs/architecture.md` and `docs/decisions.md` instead.
