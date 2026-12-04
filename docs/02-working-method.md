# 02 – Working method

## Roles

| Role | Task | Permissions |
|---|---|---|
| **Lead** (main session) | plans, writes briefs, integrates, reviews diffs, commits, reports | everything, sole committer |
| **Implementer** (per area) | builds per brief, writes tests too | writes, no Git writes |
| **QA** | runs the final full gate when named its owner, writes tests, changes no product code | writes tests only |
| **Adversarial reviewer** | looks for bugs, contradictions with docs, decisions never made, missing tests | read-only |
| **Architecture reviewer** [new] | coupling, module boundaries, interface stability, naming, duplicates, band-aids | read-only |
| **Security/privacy** | secrets, data flow, dependencies, legal texts | read-only |
| **UX** (only with a UI) | usability, comprehensibility, accessibility | read-only |
| **Domain reviewer** (only with domain content) | language, law, domain logic | read-only |

Shared criteria: [templates/roles/](../templates/roles/). Host adapters:
[Claude](../templates/agents/) and [Codex](../templates/codex/agents/); setup and permission limits in
[09](09-host-adapters.md). Only create roles the project needs ([06](06-project-types.md)).

### Senior engineering responsibilities [new]

The implementer, adversarial reviewer and architecture reviewer carry senior engineering responsibilities;
their existing role identifiers stay unchanged. Seniority means explicit judgement and evidence, not an
additional agent or a guaranteed outcome:

- **Implementer:** idiomatic, readable implementation; self-check of the diff; rationale for new patterns
  or abstractions (problem, simpler alternative, trade-off); tests for observable behaviour.
- **Adversarial reviewer:** independent code review for correctness, local maintainability, testability
  and project conventions, with a concrete scenario for each finding.
- **Architecture reviewer:** cohesion, coupling, ownership of state, contracts and the effect of a plausible
  future change; checks design trade-offs and structural ADRs.

Apply [03, design quality](03-engineering-standards.md#design-quality-and-patterns-new). Formatter/linter
own mechanical style; reviewers name the standard or evidence behind required fixes and separate optional
suggestions. Design judgement remains a weak gate. Briefs specify conventions and checks; the lead verifies
that reports contain this evidence before integration. Reviewers receive criteria and the diff, not the
implementer's self-assessment or the lead's conclusion.

### Reporting verification results [new]

Use concise English for all lead-to-agent and agent-to-lead messages. Keep commands, identifiers, quoted requirements and diagnostics verbatim. Reply in the language the user is currently using. Follow language switches and explicit requests for a reply language. Verify this by inspecting a brief and its reply.

The person running a check reads its full output and keeps it in a log the lead can open.
In the handoff, give the exact command, exit status, observed result (such as the test count)
and log location. For a failure, quote the relevant diagnostic and give the smallest case you
reproduced. Say when reproduction is still open. List skipped checks explicitly.
The lead verifies the summary against the log before accepting the change.

## Flow per change (phases)

Size: **S** (small, unambiguous and low risk, such as a typo), **M** (several files, one topic),
**L** (cross-cutting, data model, security/privacy, new modules, new project). Even a one-line
permission change follows the L path. Run the project checks at every size.

| Phase | Content | S | M | L |
|---|---|---|---|---|
| 0 Orient | `PROJECT_RULES.md`, handover, `git status/log`, find the commands for the gates | yes | yes | yes |
| 1 Define | goal, verifiable criteria, non-goals, affected areas; human decisions as "proposal/open" | brief | yes | yes |
| 2 Plan | visible approach, risks, tests, **refactoring share** (§ below), migration risk | concise plan before edits | inline before edits | planner (role or generic planning tool) when available; otherwise inline |
| 3 Implement | bugfix: failing test first; implementer reports only with a green quick profile (without one: the full gate with its own out dir) and its log path [new] | lead may edit directly [new] | brief the implementer | brief the implementer |
| 4 Verify | quick profile (or fallback full run) green and its log read before any review [new]; read the real output | quick optional; the one full run follows in phase 6 | yes | yes |
| 5 Review | inspect the diff against the acceptance criteria; reviewers get the gate-log paths and assigned checks and never run the full gate [new] | focused diff check by the lead | independent adversarial and architecture reviews plus applicable specialists | as for M |
| 6 Findings | fix confirmed ones, check disputed ones against the code, rest to the backlog; quick profile again, re-review changed areas; phase 8 docs written; then one full gate run on the final diff [new] | fixes from the diff check, then the only full run | | |
| 7 Report | what, how checked, findings, risks, open questions, **what was not done** | follow project commit rule | follow project commit rule | wait for approval |
| 8 Commit + handover | small, thematic commits; handover (current state only), decisions, lessons; IT concept only if structure, security, privacy, operations or fallbacks changed | | | |

Report at the end of every milestone and wait for human approval. Releases and
steps with external effect or that are hard to reverse (deploy, publication, server, email,
deletion) need the human's explicit approval, anew each time.

### When the gate runs [new]

The full gate is slow, so it runs once per final diff; a quick profile (cheap gates plus unit tests,
`check.py --quick`, log `<out-dir>/check-quick.log`, labelled a partial run) covers the loop before it.
A project without a quick profile (or whose gate command has no `--quick`) uses the full gate with the
implementer's own out dir instead in steps 1 and 2, and reviewers get that log. A project may scope the quick
profile to the changed paths by ADR ([08](08-tooling-by-stack.md), "How to use", item 7) [new]; the full run
is never scoped.

1. **Implement:** the implementer runs the check command the brief names: the quick profile
   (`--quick --out-dir tmp/gate-<role>`), or without one the full gate with its own out dir. It reports only
   when that run is green, naming the log path.
2. **Verify:** before any review that run is green and the lead has read its log (or runs it itself).
   Red: fix; never review a red build.
3. **Review:** reviewers get the diff and the log paths of every quick-profile and `--only` run on it. They
   never run the full gate; read-only commands are fine. Each mechanical proof (patch equivalence, byte
   identity, counts) runs once: by the lead, named in the briefs as evidence (script and log, no
   conclusion) for spot checks, or by exactly one reviewer as its assigned check [new]. A gate the diff
   touches without a result in the named logs is reported as a brief defect "log path missing", not as
   "not checked"; results only the full gate produces stay "not verified".
   *How to verify:* every reviewer brief has the fields "Gate logs", "Evidence already produced" and
   "Assigned check" (brief templates, repository check); no mechanical proof appears in two briefs of
   one review round (review of the briefs, weak gate).
4. **Fix:** fix confirmed findings, run the quick profile again (if the project has one) and re-review
   only the changed areas, without a full run.
5. **Final run:** the phase 8 docs (handover, decisions, backlog, lessons, changelog) are part of the
   final diff, so the lead writes them first. Then the full gate runs **once on the final diff**, by one
   owner (lead or QA), before the report; the commit follows. Red: fix, quick again, re-review the
   changed areas, full run again.

Any change to the diff after the full run (an OpenSpec archive after approval, a test QA adds, a fix)
needs another full run. Never run two full gates at the same time in one working tree. Size S has no
independent reviews: the lead checks the diff (phase 5), a fix from that check comes first, then the
full gate runs once on the final diff; the quick profile is optional. Without a quick profile, the
fallback full run of step 1 counts as the final full run only if the diff does not change afterwards
(no fix, no doc update); since the phase 8 docs usually change the diff, such a project pays for two
full runs in practice, which marking quick steps avoids. An optional
[pre-commit hook](../templates/scripts/pre-commit) runs the quick profile on the working tree, never the
full gate ([03](03-engineering-standards.md) §14).

*How to verify:* in the reports and logs of a change, check that reviews started only after a green gate
log, that reviewers did not run the full gate, and that exactly one full run exists per final diff with no
overlapping full runs, and that the phase 8 docs were in the diff of the last full run. This is a weak
gate (review/log observation).

**Stable out dirs [new]:** every agent role uses one out dir, `tmp/gate-<role>` (for example
`tmp/gate-implementer-backend`; a role that runs in parallel carries its area in the name), and every brief for
that role names the same one: never `...2` or a new name per brief. Reusing one directory bounds the number of out dirs by the number of roles; a run replaces its
log, and build output where the step deletes it first. The lead's own runs use the default `tmp/gate` of `check.py`. Removing old output is a
separate, manual step ([08, Local gate output and caches](08-tooling-by-stack.md#local-gate-output-and-caches-new)).
*How to verify:* briefs and reports of a change name `tmp/gate-<role>` with a stable role name; `tmp/`
holds no numbered variants. Weak gate (review).

### Planning before implementation [new]

The planning step is a conversation requirement, not a feature of a particular host or client mode. Use
normal conversation if no planning tool is available. Before **every feature**, including S, state the goal,
testable acceptance criteria, affected areas, and a proportionate implementation plan. Surface choices that
materially affect architecture, data, interfaces, security/privacy or stack as proposals with a recommendation;
wait for the human's decision before implementing work that depends on them. Use sensible stated defaults for
small, reversible details. A short, unambiguous bugfix can go directly from reproduction and known root cause
to implementation; plan structural or wider fixes first.

An empty workspace is a new project: clarify the goal, then propose the stack and architectural direction
with one alternative before creating files or installing dependencies. An existing codebase starts with the
read-only assessment in [05](05-existing-project.md); report its actual architecture separately from any
target proposal and wait for approval before adoption changes. Preserve established project decisions unless
a material change is proposed and accepted.

*How to verify:* cold-start walkthroughs cover an empty workspace, an existing codebase, a feature with and
without architectural impact, and a small bugfix. Check that the lead waits for material decisions. For a
typo, inspect the diff and actual check results. For a permission change, look for independent reviews and
human approval before commit. This is a weak gate (review/user observation).

### Working with an OpenSpec change [new]

When the project uses [OpenSpec](10-openspec.md), create or resume a change before implementing
new or changed product behaviour. Link its requirements, scenarios and implementation tasks from the brief. A bugfix that
restores specified behaviour can cite the existing scenario and add a failing regression test.
A behaviour-preserving refactor or spelling correction can use the normal brief and checks.

In review, trace each changed scenario to the diff and a test or recorded manual result. Report
the OpenSpec validation result alongside the project checks. Keep the change active through review,
fixes and the applicable approval. Then archive it, inspect the specification diff, rerun the full
project check and link the current specification or archived change in the handover. An unfinished change keeps its
active ID and next task in the handover.

### Which review when

| Change touches | Reviewer |
|---|---|
| anything non-trivial (M/L), decisions | Adversarial |
| M/L changes, especially modules, interfaces, data model and larger restructurings | **Architecture** [new] |
| changes to UI behaviour, accessibility or the meaning of user-facing text | UX |
| storage, accounts, sync, payment, analytics, server, secrets, dependencies | Security/privacy |
| domain content (language, law, domain logic) | Domain reviewer |

## Refactoring and "no drive-by restructuring" – the resolved contradiction [new]

Two rules seem to conflict: *No restructuring on the side* (otherwise every diff becomes
unreviewable) and *Refactoring as the default* (otherwise a patchwork emerges). Resolution:

- Refactoring is **planned in phase 2**, not done on the side.
- Scope: only the **touched module** (and its interface), not "whatever catches my eye".
- **Behavior-preserving**: gates green before and after the restructuring; if tests are missing, tests first, then restructure.
- **Its own commit** (before the functional change), so diffs stay readable. Flow, since only the lead commits:
  restructuring step → quick profile → full gate (the restructuring gets its own commit) → **lead commits the restructuring** →
  functional step → quick profile → reviews → fixes → full gate on the final diff → commit.
  With restructuring plus function there are thus two implement/verify rounds; the reviews run across both commits.
- **Size S:** only the smallest things in the touched code (names, dead code, an obvious duplicate in the touched lines); everything else goes to the backlog.
- Everything further is written to the backlog as a follow-up task, with the location.
- Larger restructurings (several modules, interface change) are L: with plan, ADR and approval.

Details and triggers: [03](03-engineering-standards.md) §4.

## Briefs to agents

Template: [templates/briefs.md](../templates/briefs.md). Mandatory parts: goal, criteria, **files and
doc sections to read**, off-limits areas, verification commands, "do not commit", what comes back.
Do not include backstory. Independent work in parallel, but on **different files and
different build directories** (parallel agents must not overwrite each other's output). Verification
commands follow [When the gate runs](#when-the-gate-runs-new): the quick profile (or the fallback full
run) for implementers, the gate-log path and no full gate for reviewers. Documents belong to one agent each. Exception "docs in the same commit": The implementer names in the report which docs/ADRs need to change; the lead (or a docs brief) updates them before committing.

## Model choice [proven]

| Task | Model |
|---|---|
| Adversarial, security/privacy, server, payment, keys, data model, new interface, domain content | strongest |
| Architecture review | strongest |
| UX review, text review, updating docs, QA runs, mechanical changes, renames | cheaper |

Rule of thumb: Where a mistake is expensive or reasoning matters, strong; where things are read, measured or
phrased, cheap. The project lessons record what has proven itself.

### Session and model for the lead [new]

Written by tier, not by model name, because models change; the project names the current models in `docs/lessons.md`
with a date ("model table last checked: ..."). Re-check that table when a new model family appears.

| Lead task | Tier |
|---|---|
| Everyday lead work: plan, brief, read diffs and reports, commit, report | cheaper/fast |
| Decisions with lasting effect (architecture, data model), security/privacy, hard debugging, legal or money topics | strongest |
| Role agents | set per role file (table above), independent of the lead's model |

When the lead should **suggest a new session** (it says so in one line, with the reason, and never in the middle of a step):
1. **Safe point:** everything committed, handover current, handover section "In progress" empty.
2. **Context is long**, or the topic changes (e.g. backend to UI, project to playbook), or about every 2-3 steps in a long milestone.
3. Never while an agent is running or a step is half done.

When the lead should **suggest a different model**: before security/privacy decisions or an architecture decision (strongest tier),
and when the work turns into mechanical routine (cheaper tier). It names the reason and leaves the choice to the user.

*How to verify:* the cold-start test ([below](#handover-and-memory)) passes at every suggested session change; a model
suggestion appears in the report with its reason. Weak gate (reviewer / user observation).

## Handover and memory

- **Handover:** current state only, next steps, open decisions. History goes to the archive and is only searched, never read in full.
- **Current state, not a chronicle [new]:** core documents (handover, decisions, architecture, backlog, roadmap, IT concept,
  lessons) hold the current valid state only. History moves verbatim to `docs/archive/` (searched, never read whole; the handover
  keeps `docs/handover-archive.md`). `architecture.md` is rewritten to the as-is state, not appended to. Superseded decisions move
  verbatim to `docs/archive/decisions.md`; done or dropped backlog items to `docs/archive/<milestone>/`. If the project keeps plans,
  briefs or review reports as files, they live in `docs/plans/` and move to `docs/archive/<milestone>/` at consolidation; `docs/plans/`
  and the archive are excluded from link and path checks. Byte budgets per file in `check_docs.py` enforce
  this; an adopted project starts at the playbook default, or at its current size only where a document is already larger, and lowers the budget at each consolidation (raising a budget the project
  already set is a review finding; setting the initial value at adoption is not). *Why:* documents of 100-150 KB can no longer be read whole by an agent. *How to verify:* S gate (budgets, ADR checks)
  plus review.
- **Work in progress is written ahead [new]:** before a step is handed to an agent (phase 3), the lead writes an
  "In progress" entry into the handover: step, brief/agent, files expected to change, how to resume. It is cleared in
  the commit that finishes the step. *Why:* a session can end mid-step (crash, restart to load new agents, context
  limit); otherwise uncommitted files sit on disk while the handover still describes the previous state, and the next
  session cannot tell finished from half-done work. *How to verify:* phase 0 compares `git status` with the
  "In progress" entry: uncommitted changes without an entry, or an entry without changes, are a finding (secured by
  review and the cold-start test only, a weak gate until a script checks it).
- **Decisions:** numbered and dated, with "who decided" ([templates/docs/decisions.md](../templates/docs/decisions.md)).
- **Lessons:** short, recurring mistakes, model choice, proven task slicing.
- **Progress board** (optional, lead only): quick entry for long projects.
- **Cold-start test** per milestone and after long pauses: is the handover enough to continue without questions?
  It includes `git status`: does the working tree match the handover's "In progress" entry?

### Consolidation [new]

Triggers: a budget warning or failure from `check_docs.py`, or the user asks; at milestone end only if `check_docs.py` warns. Size M,
own commit, no feature in it, meaning-preserving. A budget failure caused by the current change in the handover, decisions or backlog
may be resolved in its commit only by moving that file's history verbatim to its archive; for other core documents, consolidate
first and commit the change afterwards. A full consolidation stays separate. It runs through the normal phases:

- **Define:** which docs exceed or approach their budget; goal: all within budget, no meaning changed.
- **Plan:** list what moves to the archive, what is condensed, and which decision statuses need the user's decision (asked
  together, one recommendation each; status changes are the user's decisions).
- **Implement** (implementer with a cheaper model): (1) update as-of lines, milestone status and stale references such as forward
  references ("created in M0") to files that exist, renamed skills and outdated decision ranges; decision log entries are excluded
  (they change only in status or move verbatim); (2) move superseded decisions verbatim to
  `docs/archive/decisions.md`, and so may accepted entries that are fully implemented and enforced by a gate or
  recorded in `docs/architecture.md` or `PROJECT_RULES.md` (ask the user, one recommendation each; references still
  resolve because the archive counts); (3) replace duplicated numbers and rules by a link to their single source; (4) move handover history to
  `docs/handover-archive.md`, finished plans and done backlog items to `docs/archive/<milestone>/`; (5) remove lessons that now live as a rule
  or gate, naming that rule or gate in the report; for (3) and (5) the report pairs **each clause** of the removed text with the
  rule, gate or source text that covers it; a clause without cover is kept in the document [new]; (6) reconcile the IT concept with the decision log (at milestone end this is
  the IT-concept re-check).
- **Verify:** `check_docs.py` and the full gate. Where the project has the optional helper `check_moved.py` [new], run it on
  the consolidation diff: it lists every removed line of an active document that appears nowhere else verbatim (not in an
  archive, not moved within the active documents). Its scope is `MOVE_GLOBS` plus the archives; changed documents
  outside it are listed as not checked, so widen `MOVE_GLOBS` to every document the consolidation touches. It exits 1
  whenever text was condensed, a document was not checked or no line was checked, so it is evidence, not a pass/fail
  gate: the report names each listed line as condensed, covered (with its clause cover) or deleted on purpose.
- **Review:** adversarial review only (overrides the M row for consolidation), checking meaning preservation: text the plan lists as moved is verbatim in the archive (the `check_moved.py` output, where available, is evidence), deletions are named in the report with the clause-by-clause cover of (3) and (5), a sample of doc statements against code. Architecture review only when `architecture.md` content changes beyond moving text. No new role.
- **Report:** sizes before and after, open status questions. Then commit and run the cold-start test.

*How to verify:* budget gate (S) plus review of the consolidation diff and the clause cover (R), with the `check_moved.py`
list as evidence where the project has it [new].

### IT concept as a living document [new]

If the project has an IT concept (`docs/it-concept.md`, template [it-concept.md](../templates/docs/it-concept.md); required or optional per
[06](06-project-types.md)), it is updated in the same commit only when the change alters structure (new module, interface or dependency), security, privacy,
operations or fallbacks. Decisions and their status changes are referenced by number and reconciled at consolidation and at milestone
end. At the end of every milestone the lead re-checks its as-of line, the key-figures table and the risk and milestone chapters
before the milestone report.

**Single source:** the IT concept explains the why in context and links; it copies no numbers, versions or contracts (home: `docs/architecture.md`)
and no decision date, status or decider (home: `docs/decisions.md`); it cites decision numbers and links. Only exception: the key-figures table in its management summary, where every
row names source and date. Unconfirmed items stay "proposal" or "open"; a missing reason is written as "reason not documented", never invented.
On a contradiction the decision log wins, then the architecture document; the IT concept is corrected.

*How to verify:* the review step compares the diff with the IT concept (a structure, security, privacy, operations or fallback change without a
matching update, or a copied number without source, is a finding). The docs gate (`check_docs.py`) covers its links and quoted paths only.
Weak gate (review only) for completeness and drift.

## Reading order for agents

`PROJECT_RULES.md` → `docs/lessons.md` → own role file → only the files/sections named in the brief.
Reviewers additionally the responsible document (e.g. `architecture.md`). Never the whole handover or the archive.

## Reports to the human

Short, in the human's language: what changed, how checked (real results), review result
(confirmed/fixed/open), risks, open questions with **one recommendation per question**, what was deliberately
not done. Collect questions and ask them together, not one by one.
