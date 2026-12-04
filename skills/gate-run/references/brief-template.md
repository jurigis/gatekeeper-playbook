# Brief template for implementing agents

```
Goal: <one sentence, user-visible outcome>
Type/size: <bugfix|feature|refactor> / <S|M|L>

Read first: <PROJECT_RULES.md, lessons file, exact doc sections, exact source files>
Acceptance criteria: <OpenSpec change ID, scenario and task references if used; otherwise testable criteria>
Constraints: <project rules that apply: language, style, a11y, privacy, no new deps, ...>
Design quality: <architecture sections, language/framework conventions, formatter/linter checks>
New patterns/abstractions: <report problem, simpler alternative, trade-off; ADR/approval for structural changes>
Do NOT: touch <areas>, commit, change decisions, add features beyond the criteria,
        build into shared output directories (use tmp/gate-<role>, the same name in every brief for this role).
Tests: <what to add/update; bugfix = failing test first>
Communication: reply to the lead in concise English. Preserve quoted evidence verbatim.
Verify with: <quick profile, e.g. <check> --quick --out-dir tmp/gate-<role>; without a quick profile the full
             gate with --out-dir tmp/gate-<role>; extra commands>
Report only when that run is green; name its log path.
For each check: read the full output. Give command, exit status, result and log location.
For failures: include the diagnostic and smallest verified reproduction, or mark reproduction pending.
Return: changed files, checks run or skipped, design self-check and rationale for new
abstractions, open questions, follow-ups noticed.
```

## Reviewer brief (read-only)

```
Review <diff/files>. You are read-only.
Gate logs: <path of every quick-profile and --only run on this diff, and of the full run if one exists>.
Do not run the full gate. If a gate the diff touches has no result in these logs (or this field is empty),
report a brief defect "log path missing" to the lead, not "not checked".
Evidence already produced: <script or command and log of each mechanical proof the lead ran (patch
equivalence, byte identity, counts), without its conclusion; or "none">. Spot-check it; do not repeat it.
Assigned check: <mechanical proofs only this reviewer runs, or "none">. Run no other mechanical proof;
name a missing one as a finding.
Attack, do not confirm: find bugs, regressions,
contradictions with <docs>, missing tests, unjustified assumptions, decisions the user never made.
Where OpenSpec applies, trace each changed scenario to the diff and a test or recorded manual result.
Check readability, testability and idioms against <project standards>; require a concrete scenario
for unnecessary complexity or patterns. Formatter/linter own mechanical style.
Return findings ranked by severity with file:line, a concrete failure scenario each, and a
standard/evidence and verdict per finding (confirmed / plausible). Separate required fixes from
optional suggestions. No fixes, no praise.
The handover's "In progress" entry is written before the step and cleared before the commit, so
depending on when you review, the diff may or may not show it; neither is a finding by itself.
```

## Architecture review brief (read-only)

```
Review <diff> against <architecture doc> and the architecture reviewer checklist.
Gate logs: <path of every quick-profile and --only run on this diff, and of the full run if one exists>.
Do not run the full gate. If a gate the diff touches has no result in these logs (or this field is empty),
report a brief defect "log path missing" to the lead, not "not checked".
Evidence already produced: <script or command and log of each mechanical proof the lead ran (patch
equivalence, byte identity, counts), without its conclusion; or "none">. Spot-check it; do not repeat it.
Assigned check: <mechanical proofs only this reviewer runs, or "none">. Run no other mechanical proof;
name a missing one as a finding.
Read the architecture/ratchet results in those logs; a result only the full gate produces is not verified.
Report boundary violations, interfaces without validation/contract test/ADR, naming, duplication,
patches without expiry, swallowed errors, untested fallbacks, performance risks. Location + scenario +
standard/evidence per finding; separate "must fix" from backlog debt and label optional suggestions.
```
