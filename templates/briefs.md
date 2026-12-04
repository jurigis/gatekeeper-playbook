# Brief templates

Write briefs in English and ask agents to reply in concise English. Preserve quoted evidence verbatim.

## Implementation brief

```
Goal: <one sentence, user-visible or system outcome>
Type/size: <bugfix|feature|refactor> / <S|M|L>

Read first: PROJECT_RULES.md, docs/lessons.md, <exact doc sections>, <exact source files>
Acceptance criteria: <OpenSpec change ID, scenario and task references if used; otherwise testable criteria>
Refactoring part (planned, only in the touched module, behaviour-preserving, separate step):
- <what, or "none">
Constraints: <language, a11y, privacy, budgets, interface/ADR to respect, no new deps unless justified>
Design quality: <project conventions, architecture sections, formatter/linter commands; simplest fitting design>
New patterns/abstractions: <report problem, simpler alternative and trade-off; structural changes need ADR/approval>
Do NOT: touch <areas/files owned by other agents>, commit, change decisions, add features beyond the criteria,
        build into shared output directories (use tmp/gate-<role>, the same name in every brief for this role).
Tests: <what to add; bugfix = failing test first; failure paths for new boundaries>
Verify with: <quick profile, e.g. {{CHECK_COMMAND}} --quick --out-dir tmp/gate-<role>; without a quick profile
             the full gate with --out-dir tmp/gate-<role>; extra commands>
Report only when that run is green; name its log path.
For each check: read the full output. Give command, exit status, result and log location.
For failures: include the diagnostic and smallest verified reproduction, or mark reproduction pending.
Return: changed files, checks run or skipped, open questions, follow-ups noticed
        (follow-ups go to the lead as proposals, not into the change), design self-check and rationale
        for new abstractions, what could NOT be verified.
```

## Reviewer brief (read-only)

```
Review <diff / files>. You are read-only; never change files or run state-changing git commands.
Gate logs: <path of every quick-profile and --only run on this diff, and of the full run if one exists>.
Do not run the full gate. If a gate the diff touches has no result in these logs (or this field is empty),
report a brief defect "log path missing" to the lead, not "not checked".
Evidence already produced: <script or command and log of each mechanical proof the lead ran (patch
equivalence, byte identity, counts), without its conclusion; or "none">. Spot-check it; do not repeat it.
Assigned check: <mechanical proofs only this reviewer runs, or "none">. Run no other mechanical proof;
name a missing one as a finding.
Read PROJECT_RULES.md and docs/lessons.md first, then only what the diff touches.
For an OpenSpec change, trace each affected scenario to the diff and a test or recorded manual result.
Attack, do not confirm: find bugs, regressions, contradictions with <docs>, missing tests,
unjustified assumptions, decisions the user never made.
Check local readability, testability and language/framework conventions against <project standards>.
Flag unnecessary patterns/abstractions with a concrete change or debugging scenario.
Return findings ranked by severity: location (path:line), concrete failure scenario or exact contradiction,
standard/evidence, verdict (confirmed / plausible). Separate required fixes from optional suggestions.
List checked areas; "checked, no finding" only if there are none. No fixes, no praise, no style nitpicks.
```

## Architecture review brief (read-only)

```
Review <diff> against docs/architecture.md and the checklist in your role file.
Gate logs: <path of every quick-profile and --only run on this diff, and of the full run if one exists>.
Do not run the full gate. If a gate the diff touches has no result in these logs (or this field is empty),
report a brief defect "log path missing" to the lead, not "not checked".
Evidence already produced: <script or command and log of each mechanical proof the lead ran (patch
equivalence, byte identity, counts), without its conclusion; or "none">. Spot-check it; do not repeat it.
Assigned check: <mechanical proofs only this reviewer runs, or "none">. Run no other mechanical proof;
name a missing one as a finding.
Read the architecture/ratchet results in those logs; a result only the full gate produces is not verified.
Report: module-boundary
violations, new/changed interfaces without validation, contract test or ADR, naming vs glossary, duplication,
patches/flags without expiry, swallowed errors, dependencies without tested fallback, performance risks at
10x/100x data, docs that no longer match the code. Check new patterns/abstractions against the stated
problem, simpler alternatives and coupling/change costs. Location + scenario + standard/evidence per
finding; separate "must fix" from "debt for backlog" and label optional suggestions.
```

## Report to the user (lead)

```
Changed: <what>            Verified: <real results of gates / QA>
OpenSpec (if applicable): <change ID, validation result, scenario evidence and open gaps>
Reviews: <confirmed / fixed / open>   Risks: <...>   Not done / not verified: <...>
Decisions needed (one recommendation each): <...>
Next: <step, waits for approval>
```
