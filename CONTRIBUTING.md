# Contributing

Thank you for helping to improve the Gatekeeper Playbook. Rules for changes:

## Language

All repository content is English so that the playbook is usable by an international audience and stays
consistent. You may discuss in any language; files, commit messages and comments are English.

An exception is allowed only for a template or example that explicitly needs multi-language content
(for example a localized-content template):

- whole file: add its path to `MULTILANG_FILES` in `scripts/check_language.py`;
- single line: add the marker `language-check: allow` on that line.

Keep exceptions small, and keep the surrounding instructions English.

**Verification (gate):** `python scripts/check_language.py` fails on non-ASCII letters (accents, umlauts,
other scripts) outside marked exceptions. It does not detect another language written without special
letters: that stays a review task (weak gate).

## Rules for new content

1. A new rule needs a **verification method**; otherwise it is not included (see
   `docs/03-engineering-standards.md`).
2. Mark unproven content as **[new]**; promote to **[proven]** only after use in a real project.
3. No project-specific content: product names, customer data, local paths, servers, personal data.
4. Update the changelog in `docs/07-status-and-gaps.md` and, if a convention changes, the version in
   `plugin.json`, `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` (keep versions equal).

## Field reports

Projects that use the playbook report observations (time, tokens, duplicated work, rules that did not fit)
with the GitHub issue form "Field report" (`.github/ISSUE_TEMPLATE/field-report.yml`):

- one issue per report, one numbered finding per observation;
- bundled per milestone or at the end of an experiment; a bug that blocks work goes in right away as its
  own issue;
- each finding names phase or skill step, observation, evidence, proposal, verification method, size and
  known overlaps with open proposals in `docs/07-status-and-gaps.md`;
- cost evidence is wall time per gate run (from the gate log) and the number of gate runs and review or
  fix rounds; agent tokens only if the host reports them, with the host named, because hosts count
  differently;
- the rules for new content above apply: no project-specific content, and a proposal without a
  verification method stays open.

The maintainer assigns FR numbers when findings are recorded as open proposals.

## Before every commit

```sh
python -B scripts/check.py
```

Requires Python 3.12+, Git and Claude Code CLI (CI installs version 2.1.330).
The command installs nothing and requires no API key. It runs the language gate (including new,
non-ignored files), local inline Markdown link target checks, plugin metadata consistency checks, the
reviewer brief fields (gate logs, evidence already produced, assigned check),
regression tests, `claude plugin validate .`, and whitespace checks for unstaged and staged diffs.
Missing tools and failed checks
fail the command. Run it locally and in CI with the same arguments.

The repository check also parses Codex role TOML and verifies that both host adapters reference the
shared roles. Regression fixtures export the standalone skill into a temporary directory and verify
its resources; no user skill directory is changed. This does not validate actual Codex client loading.

Link checks validate file targets, not heading fragments, remote URLs or all Markdown syntax.
Placeholders in templates/examples are intentional; the repository check does not reject them globally.
Design quality, provenance and secret review remain review responsibilities; these checks do not
replace them. The CI workflow runs on Linux and Windows on pushes and pull requests.

Also search the change for `{{` leftovers outside `templates/`, and for secrets.
