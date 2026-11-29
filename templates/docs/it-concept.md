# IT concept: {{PROJECT_NAME}}

| | |
|---|---|
| **Document type** | IT concept (architecture, security, operations) |
| **Project** | {{name and one-line description}} |
| **Version** | {{0.1}} |
| **As of** | {{date}} ({{milestone or commit the content reflects}}) |
| **Status** | <draft, not approved / approved by {{role}}> |
| **Responsible** | {{role}} |
| **Approval** | {{who approves; "open" if not decided}} |
| **Distribution** | {{owner, operator, reviewers, new contributors}} |

| Version | Date | Change |
|---|---|---|
| {{0.1}} | {{date}} | First version |

**Status terms:** "decided" (the human decider has accepted it, ADR number named), "proposal" (not confirmed; say who
proposed it), "open" (not settled), "planned ({{milestone}})" (decided, not built). Statements without "planned" describe the
current state. Never upgrade a status here; it changes only when the ADR changes. If the project did not record a reason,
write "reason not documented"; do not invent one.

*How to use this template: copy it to `docs/it-concept.md`, fill it from the **actual** project and delete these hint lines
(in italics). Search for leftover `{{` placeholders before committing. Every chapter starts with one key statement (one or two
sentences). **A fact has one home:** numbers, budgets, versions, pins, licences and contracts live in `docs/architecture.md`;
decision number, date, status and decider live in `docs/decisions.md`; terms in `docs/glossary.md`. This document explains the
why in context and links there; a copied value becomes a stale second source. The only exception is the key-figures table in
the management summary: every row carries its source and date. On a contradiction `docs/decisions.md` wins, then
`docs/architecture.md`; fix this document.*

*Scaling (project type per playbook docs/06, "Project types"): where the IT concept is optional and not written, `decisions.md` plus
`architecture.md` suffice. M: management summary and chapters 1, 3, 4, 7, 11 are enough. L, or any server, stored data or
privacy relevance: all chapters. A dropped chapter gets one line "not applicable: {{reason}}".*

## Management summary

**Key statement:** {{what the system is, for whom, and its state (planned / in build / live), in two sentences.}}

**Purpose and benefit.** {{Why the system exists; who gains what.}}

**The solution in five sentences.** {{Numbered 1-5: building blocks, data flow, main technologies, protection, quality gate.}}

**Key figures** (the sources own the numbers; this is an excerpt)

| Figure | Value | Source, as of |
|---|---|---|
| {{e.g. resource budget}} | {{value}} | `docs/architecture.md` §{{n}}, {{date}} |
| {{e.g. cost cap}} | {{value, status}} | {{decision number or document}}, {{date}} |
| {{e.g. quality gates}} | {{n live, n skipped}} | gate command run, {{date}} |

**Key decisions.** {{One line, names only; details in chapter 4.}} **Key risks.** {{Top 3; details in chapter 11.}}

**Status and next steps.** {{What runs where today, what needs explicit approval, next milestones, decisions the owner must make (11.2).}}

## 1 Starting point and goals

**Key statement:** {{the problem and the goal in two sentences.}}
*Belongs here: problem, audience, history that shapes decisions, goals, non-goals, scope. Not here: feature lists copied from the design.*

{{Starting point; goals (3-6 bullets, link to the design); non-goals and outcomes that count as failure.}}

## 2 Requirements

**Key statement:** {{which requirements shape the architecture most.}}
*Belongs here: why each requirement matters and where it comes from. Not here: budget or target numbers (link `docs/architecture.md`).*

### 2.1 Functional
{{Short list, linked to the design or specification.}}

### 2.2 Non-functional

| Area | Requirement (no numbers) | Reason / source |
|---|---|---|
| {{performance, availability, cost, privacy, maintainability, language}} | {{...}} | {{decision number or document}} |

### 2.3 Legal and privacy
{{Who owns legal texts; open legal questions marked "open", never as fact. This document is not legal advice.}}

### 2.4 Roles and stakeholders

| Who | Role |
|---|---|
| {{owner, domain expert, other teams, agent team}} | {{what each decides, approves or implements; details in `docs/team.md`}} |

## 3 Solution architecture

**Key statement:** {{the building blocks and the rule for who may depend on whom.}}
*Belongs here: overview diagrams, flows, why the structure looks like this. Not here: module tables, field lists, contract details (link `docs/architecture.md`).*

### 3.1 System context
{{Diagram (Mermaid or image) of actors, building blocks and external services; table block / purpose / state (planned, in build, live).}}

### 3.2 Layers and dependency direction
{{Layers or modules, direction of dependencies, the gate that enforces them.}}

### 3.3 Key flows
{{One diagram per important flow (a request, an import or sync) with one line per step; failure branches belong to chapter 7.}}

### 3.4 Interfaces and data model
{{Table interface / kind (internal, external) / essence of the contract (one line, link). Data: what exists, what is planned; changes additive, migration plus test with old data.}}

## 4 Architecture and technology decisions

**Key statement:** {{the guiding principle behind the decisions; what is not decided is marked as such.}}
*Belongs here: one overview table plus connected prose for the weighty decisions. Not here: decision date or decider, numbers, versions.*

| Topic | Decision | Reasons | Rejected alternatives | Status | ADR |
|---|---|---|---|---|---|
| {{topic}} | {{short}} | {{short, or "reason not documented"}} | {{alternatives with reason, or "reason not documented"}} | decided / proposal / open | {{number}} |

{{Subsections for decisions that need more than a table row: why, rejected, consequences and risks, the gate or test that secures it.}}

## 5 Security and privacy

**Key statement:** {{what is protected against whom, and which data leaves the system.}}
*Belongs here: data kinds and flow, threats with countermeasures, who owns open legal points. Not here: secret values, personal data, vendor contract terms.*

| Topic | Measure | Source |
|---|---|---|
| {{secrets, logs, personal data, data leaving the system, abuse and cost protection, dependencies, access and roles}} | {{measure}} | {{decision number or rule}} |

{{Threat table (threat, countermeasure, state). Review duty: which changes need a privacy or security review.}}

## 6 Operations

**Key statement:** {{where it runs, who may touch production, how changes get there.}}
*Belongs here: what exists today and what is only planned (say so plainly). Not here: resource numbers, credentials, runbook steps.*

| Topic | State (exists / planned / open) |
|---|---|
| {{environment and protection of production; processes or containers; configuration; deployment, update, rollback; monitoring and alerts; backup and restore; dependency updates}} | {{...}} |

## 7 Failure, emergency and fallback concept

**Key statement:** every dependency has a defined, tested behaviour on failure; a fallback that was never tested does not exist.
*Belongs here: per dependency what the user sees and whether it is tested; emergency steps (e.g. stop spending). Not here: timeout and retry numbers (link `docs/architecture.md`).*

| Dependency | Behaviour on failure (short) | State (tested / planned) |
|---|---|---|
| {{dependency}} | {{...}} | {{...}} |

{{Known gaps with backlog ids.}}

## 8 Quality assurance and test

**Key statement:** {{how quality is secured and which gates are weak (review only).}}
*Belongs here: the gate command, test strategy, reviews, evaluations, per-milestone routine. Not here: thresholds copied from `PROJECT_RULES.md`.*

<Gate command `{{CHECK_COMMAND}}`, gates skipped or not wired; test strategy; which reviews apply; agent reports are claims; evaluations if the product needs them.>

## 9 Migration, rollout and milestones

**Key statement:** {{how the system gets to production and what must be true before it goes public.}}
*Belongs here: milestone sequence, rollout gates, migration or cut-over approach, rollback idea. Not here: scope lists and definitions of done (link `docs/roadmap.md`).*

| Milestone | Purpose (one line) | State (done / planned) |
|---|---|---|
| {{M0}} | {{...}} | {{...}} |

## 10 Costs and economics

**Key statement:** {{what drives cost and what caps it.}}
*Belongs here: cost drivers, caps and quotas, who pays, how spending is monitored. Not here: vendor price lists; every figure is marked decided, proposal or estimate, with source and date.*

{{Table cost driver / handling / source.}}

## 11 Risks and open points

**Key statement:** {{the biggest risks and the decisions still owed.}}
*Belongs here: risks with countermeasure and backlog id, open decisions with their owner, assumptions with a check. Not here: backlog detail.*

### 11.1 Risks

| Risk | Countermeasure / state | Id |
|---|---|---|
| {{risk}} | {{...}} | {{backlog id or decision number}} |

### 11.2 Open decisions
{{List, each with the owner who decides.}}

### 11.3 Assumptions
{{Not proven; each with its source and how it will be checked.}}

## Appendices

**A Document map.** {{Table fact / leading document: `PROJECT_RULES.md`, `docs/decisions.md`, `docs/architecture.md`, `docs/roadmap.md`, `docs/glossary.md`, `docs/backlog.md`, `docs/handover.md`, `docs/lessons.md`, `docs/team.md`. This document explains the context and owns no numbers or versions.}}

**B Terms and abbreviations.** {{Terms live in `docs/glossary.md`; list only the abbreviations used here.}}

**C Maintenance.** Update this document in the same commit only when the change alters structure (new or changed module, interface or
dependency), security, privacy, operations or fallbacks. Decisions and their status changes are referenced by number and reconciled
at consolidation and at the end of every milestone (as-of line, chapters 9 and 11, version history). The lead checks this in the review step; a change without a
matching update is a review finding (weak gate, review only).
