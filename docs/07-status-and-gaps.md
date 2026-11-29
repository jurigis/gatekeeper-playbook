# 07 – Status, Gaps, Maintenance

## What is proven and what is new

**[proven]** (used by an agent team through several milestones, reviews and releases of a real
project): lead/agent separation; read-only, independent reviewers;
"agent reports are claims"; "proposal/open" instead of inventing; numbered, dated
decision log; handover only with current state plus archive; lessons file (≤ 80 lines) with
model choice; briefs with file names instead of backstory; continue agents instead of restarting; review on the
diff; one document per agent; separate build directories for parallel agents; one
entry command for everything; budgets as a number with a script (size); test that blocks forbidden terms;
offline first, outbox with backoff, "timeout counts as offline", gradual loss of functionality; update test;
approval gate after every milestone.

**[new]** (added on request, no long-term experience yet): host-independent planning before features and
project setup; architecture reviewer and module boundaries as a
gate; interface contracts and contract tests as a standard; naming/glossary rules; refactoring as a
standard with ratchet and resolved contradiction with "no refactoring in passing"; formal error classes
and fallback table per dependency; performance budgets for runtime (not just size);
adoption path for existing projects with baseline.

## Known gaps and open points

- **Concrete tools:** a first mapping exists for Node/TypeScript, Python, Java/Kotlin and Go ([08](08-tooling-by-stack.md)): verified against sample projects in Docker, never in a real project, all **[new]**. Exception: Maven (Java) was verified in a real project on a dirty tree and twice in a row, still **[new]** (no milestone yet). Missing: other stacks (Rust, C#/.NET, PHP, mobile), a verified OWASP dependency-check, JVM licence check, Kotlin on Maven, Maven ratchet metrics, the Linux/macOS branch of the Maven Docker helper, golangci-lint v1, macOS (never run on a Mac), terminating the child processes of a timed-out command on Windows (works on Linux and macOS, best effort on Windows), and a run inside GitHub Actions.
- **Scripts:** all three are available as templates, each tested only with synthetic data (never yet in a real project): gate command `templates/scripts/check.py`, baseline/ratchet `templates/scripts/ratchet.py`, docs gate `templates/scripts/check_docs.py` (placeholders, links, quoted paths, lessons length, backlog expiry). Flag expiry is not checked separately; flags need a backlog entry.
- **CI:** a GitHub Actions template exists (`templates/ci/github-actions-check.yml`, runs the gate command; YAML syntax checked, never run on GitHub). Other CI systems (GitLab CI, etc.) have no template; they only need to call the same gate command. Not covered: deploy/release pipelines.
- **Guideline values** (400 lines, 60-line function, complexity 10) are starting values, not law; adapt per project via ADR.
- **Costs/tokens:** The model choice table is experience, not a measurement. Check with real numbers after a few projects.
- **Several humans on the team** (instead of one decision-maker) are not worked out: approvals, rights, commit rules.
- **Security and legal review by AI** replaces neither a pen test nor legal advice.
- The templates are deliberately lean; whoever creates more documents must also maintain them.

## Maintenance of the playbook

1. Lesson first in the project (`docs/lessons.md`). If it recurs in **two projects** or was expensive, it is generalized here.
2. A new rule only with a **verification method** ([03](03-engineering-standards.md)); otherwise do not include it.
3. Mark as **[new]**, after a successful milestone in a project set to **[proven]**.
4. Project-specific content does not belong here. Before every commit: search for product names, customer data, paths, servers.
5. Update the version and add a changelog entry below.
6. Language: everything here is English (see `CONTRIBUTING.md`); only templates that explicitly require multi-language content may differ. Gate: `scripts/check_language.py` (weak gate: detects non-ASCII letters only).

## Relationship to skills

The skill `gate-run` ships in this repository (`skills/gate-run/`) and is the executable short form
of the flow ([02](02-working-method.md)). The playbook provides the rationale, the standards and the
templates. In case of contradiction, the applicable project instructions and shared rules take precedence
within the host's instruction hierarchy. The repository
provides Claude Code metadata (`.claude-plugin/`) and a portable plugin manifest (`plugin.json`). A
self-contained Codex skill export is also available; see [09](09-host-adapters.md). Shared rules and
roles have host-specific entry points. End-to-end Codex installation is not yet verified.

## Acknowledgements and prior art

Ideas that are common practice and referenced here, not copied: architecture decision records (ADR, Michael Nygard), metrics ratchets,
OWASP guidance. Third-party tools are only named and invoked, never bundled: gitleaks, jscpd, osv-scanner,
ArchUnit, CycloneDX; each stays under its own licence. Further sources are to be added here if they are identified.

## Changelog

- 0.6.0: first public release. Working method, engineering standards, templates, the `gate-run`
  skill, Claude Code and Codex adapters, OpenSpec integration, adoption and upgrade workflows.
  Status of each practice as marked ([proven] / [new]) in the documents.
