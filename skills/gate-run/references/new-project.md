# New project from scratch

**Full guide and templates:** use the playbook root resolved by SKILL.md (`docs/04-new-project.md`,
`templates/`). Follow it; the steps below are the short form. For an existing project use
`docs/05-existing-project.md` (assess read-only first, approval, baseline + ratchet, no big-bang).

Run this once, then continue with the normal phases per milestone. Ask the user only the forks that change the plan; propose defaults for the rest.

## N1. Discover the project context
- Review the brief, available examples, workflows and binding rules. Ask only about gaps or conflicts
  that could change the initial decision, at most about five questions at a time.
- Cover the relevant topics from step 1 of `docs/04-new-project.md`. Summarize confirmed constraints
  and open questions, then identify the project types and modules that apply to the first milestone.

## N2. Decide the stack (proposal + trade-offs, user confirms)
- Language/framework, hosting/build, test tooling, data storage, CI. Prefer boring, well-supported choices; one recommended option, one alternative.
- Explain which modules and checks the first milestone needs. Resolve material questions before
  asking for approval; carry other open points forward.
- Propose OpenSpec for behavioural requirements and offer the brief-and-test workflow as an opt-out.
  Confirm the stack and this choice before installing tools or creating files. Use `docs/10-openspec.md`
  in the playbook root resolved by SKILL.md for the accepted setup.
- Reproducible dev environment (container or lockfile); commands wrapped in one entry point (`scripts/` or Makefile).

## N3. Write the foundations (docs are the memory between sessions)
- `PROJECT_RULES.md` plus CLAUDE.md and/or AGENTS.md entry points: project goal, sources of truth, hard rules, commands, who commits, languages and quality gates.
- `docs/roadmap.md`: milestones, Definition of Done, open questions; link to `docs/decisions.md`, the only numbered and dated decision log.
- `docs/architecture.md`: modules, data model, build/deploy.
- `docs/handover.md`: current state only; archive history elsewhere.
- `docs/backlog.md`: ideas not decided.
- `docs/lessons.md`: repeated mistakes and model choice per task type.
- `.gitignore`, `.env.example` (never secrets), licence if relevant.

## N4. Set up the team (only roles the project needs)
Copy shared roles into `docs/roles/` and the appropriate host adapters into `.claude/agents/` or
`.codex/agents/`; see references/hosts.md. Typical roles: implementer(s), QA, adversarial, architecture,
UX (if UI), security/privacy (if relevant), domain (if content/language). Split implementers by context
(own files, tools, rights or domain), not by type of work; see playbook `docs/06`. Keep both adapters aligned when
both hosts are used. Read-only role instructions alone do not enforce sandbox isolation.

## N5. Walking skeleton first
- Smallest end-to-end slice that builds, runs, tests and deploys. CI/check command green before any feature.
- Then milestones: each = scope + DoD + quality gates, delivered through the standard phases, ending at the approval gate.

## N6. Quality gates per milestone
Tests/typecheck/build green, QA on target environments (incl. update/migration path if the app stores data), adversarial review, UX review (if UI), domain/privacy reviews when relevant, fix findings, short report, wait for approval.
