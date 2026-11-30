# Agent team: {{PROJECT_NAME}}

The lead (main session) plans, briefs, integrates, verifies, commits and talks to the user. Agents are
defined by shared instructions in `docs/roles/` and adapters in `.claude/agents/` (Claude) or
`.codex/agents/` (Codex); common rules are in `PROJECT_RULES.md`. Keep only roles this project needs.

| Role (file) | Task | Rights | Model | Active |
|---|---|---|---|---|
| `implementer-{{area}}` | builds in `{{paths}}` with its tests; own {{tools/rights/domain}} | writes | strongest (default); cheaper for purely mechanical briefs | delegated work |
| `qa-tester` | runs the final full gate when named its owner, writes tests, reports reproducible failures | writes tests only | cheaper | every milestone |
| `adversarial-reviewer` | attacks results and decisions | read-only | strongest | every M/L change |
| `architecture-reviewer` | module boundaries, interfaces, naming, duplication, patches, error handling, fallbacks, performance | read-only | strongest | every M/L change |
| `security-privacy-reviewer` | secrets, data flow, dependencies, legal texts | read-only | strongest | storage, accounts, server, payments |
| `ux-reviewer` | usability, accessibility, clarity, motivation | read-only | cheaper | only with UI |
| `domain-reviewer` | domain correctness (language, law, math, ...) | read-only | strongest | only with domain content |

A role that matches a playbook role but keeps the project's existing name records the mapping in
its file column, for example `code-critic` (adversarial-reviewer). Add roles without a playbook
counterpart as rows marked (project-specific), with their purpose. Each implementer's Task column
names the files, tools, rights or domain that justify a separate agent (playbook `docs/06`).

Rules: only the lead commits; reviewers change nothing and report findings with location and scenario; the
domain reviewer does not replace a human expert; every document belongs to one agent at a time.

## Senior engineering responsibilities [new]

The existing implementer, adversarial and architecture roles carry these responsibilities:

- Implementer: idiomatic clean code, design self-check, behaviour tests and justified new abstractions.
- Adversarial reviewer: correctness, local readability, testability and compliance with project conventions.
- Architecture reviewer: cohesion, coupling, state ownership, contracts and design trade-offs.

For new patterns/abstractions, require the problem, simpler alternative and trade-off in the implementation
report. Structural changes need an ADR and approval. Formatter/linter enforce mechanical style; design
judgement is a weak gate. Review findings name a location, scenario and standard/evidence; optional
suggestions are labelled. Reviewers receive the diff and criteria independently of implementation reports.
