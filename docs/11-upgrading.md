# 11 - Upgrade an adopted project [new]

Use this workflow when a project has already copied playbook templates. Claude Code, Codex and a
shell use the same assessment. Updating a plugin or replacing a skill bundle supplies newer
playbook resources. Upgrade the project's files as a separate, reviewed change.

## Upgrade in order [new]

1. **Check the loaded playbook.** Compare the newest changelog entry of the resolved playbook (the root
   next to the loaded skill, [07](07-status-and-gaps.md#changelog)) with the target's version (its `plugin.json`
   in the upstream checkout, also for a target commit between releases); an installed plugin also shows
   its version in `plugin.json`. An older loaded version means the session runs the older skill and reads
   the older guide, even when the target checkout is newer. A newer loaded version may describe features
   the target lacks: follow the target's upgrade notes.
2. **Update first, then start a fresh session.** Update the plugin or replace the skill bundle (host
   commands in the skill's `references/hosts.md`), then start a new session so the loaded skill and
   playbook match the target. Do not assess or apply an upgrade with an older skill loaded, and do not
   update the plugin in the middle of an upgrade session.
3. **Resolve provenance:** existing manifest entries, or bases recovered as in
   [Recover a legacy base](#recover-a-legacy-base) and [Split provenance](#split-provenance-new).
4. **Assess read-only** ([Assess before editing](#assess-before-editing)).
5. **Ask once:** present the proposed diff and all outstanding owner decisions together, each with a
   recommendation.
6. **Apply after approval** through the normal gates and reviews
   ([Apply and verify after approval](#apply-and-verify-after-approval)): an ADR for deliberate
   deviations, updated `docs/playbook-adoption.json` entries, `DOC_BUDGETS` and the release's upgrade notes below.

*How to verify:* the assessment presented to the owner names the loaded playbook version and the
target; review checks that they match (weak gate).

## Record adoption

Commit `docs/playbook-adoption.json` with the adopted files. Create one entry for each copied template
you intend to track. Use a path relative to the project root, the source path under `templates/`,
the full upstream commit ID and the SHA-256 of the **upstream template** at that commit. Use forward
slashes in paths. Hash bytes after converting CRLF to LF. This keeps Windows checkouts comparable.
A customized file still records its upstream base. The project rules link to this manifest as the
source for template provenance. Record the decisions behind deliberate deviations in
`docs/decisions.md`.

If adopting from an installed bundle, verify that the files you copied came from the selected
upstream snapshot. A plugin version is a hint. When the exact source cannot be verified, record
the follow-up in the handover and leave the affected entries open. For an installed plugin,
`~/.claude/plugins/installed_plugins.json` records `gitCommitSha` for each installed version: use it as
base evidence, and confirm it by hashing the copied files against that commit. Omit the provenance row in the
project rules until the manifest exists.

Here is an example for a project that copied `gate_shell.py` from commit `BASE_REF`. Use the entries
reported for your project before committing the manifest.

```json
{
  "schema_version": 1,
  "files": [
    {
      "path": "scripts/gate_shell.py",
      "template": "templates/scripts/gate_shell.py",
      "base_commit": "<full commit ID of BASE_REF>",
      "base_sha256": "<SHA-256 of templates/scripts/gate_shell.py at BASE_REF, LF line endings>"
    }
  ]
}
```

## Assess before editing

1. Review the project rules, handover, Git status and current gate configuration. Use an initialized
   project Git repository and choose an upstream commit or tag. Use a local Git checkout of the
   playbook with the base and target commits available.
   An installed plugin or exported skill can supply the helper but may have no upstream history.
   The helper runs with Python 3.12+ and Git. It uses the target's committed templates and the
   project's working files, including local edits. It writes any merge inputs to temporary files.
2. From the project root, run the following command with the actual helper and checkout paths,
   and replace `TARGET_REF` with the chosen commit or tag.
   For Claude or Codex, ask `gate-run` to assess a playbook upgrade and provide the target.

   ```sh
   python -B /path/to/scripts/playbook_upgrade.py --upstream /path/to/playbook-checkout --target TARGET_REF
   ```

   An unchanged copy with upstream changes gets a replacement preview. An adapted copy gets a
   three-way preview using its base, working file and target. Inspect clean merges as well as
   conflicts. Missing files, linked paths and known template splits need manual review. Read each disposition
   and check for new or relocated templates by reviewing the changelog and the upstream diff under
   `templates/`. The report covers tracked paths. Exit 0 means the assessment completed, including
   when the report contains conflicts or open items. Exit 1 means an input or tool prevented it.
3. Present the proposed diff and outstanding decisions before editing. In particular, moving rules
   from an older `CLAUDE.md` into `PROJECT_RULES.md`, and moving role criteria to `docs/roles/`,
   requires checking both target templates and the project's instructions. Confirm whether any new
   template applies. Compare the project's agent definitions with `docs/team.md` and classify
   agents added since adoption, and roles the target newly requires or renames, as in the
   [role inventory](05-existing-project.md#inventory-existing-agents-and-roles-new) [new]. Without
   a `docs/team.md`, run the full inventory. Recorded role choices stay unless the owner changes them.
   `templates/CLAUDE.md` imports `@PROJECT_RULES.md` and `@docs/lessons.md` so the hard rules
   load without the model choosing to read them; never import `docs/handover.md`. Respect existing workflow choices, including OpenSpec opt-out or an active
   OpenSpec setup. The language gate under the playbook's `scripts/` is a maintainer check.

## Recover a legacy base

A base must be a commit in the checkout passed as `--upstream`. Use commit hints in old project
instructions or script headers and verify the source paths in that revision. An exact hash match establishes equivalent template contents. Multiple commits may
contain those contents, and different project files may have different bases. If a base is unclear,
search with the project working file and its earliest visible Git addition at the same path.
In the following examples, replace `TARGET_REF` with the upgrade target and `BASE_REF` with the confirmed base.

```sh
python -B /path/to/scripts/playbook_upgrade.py --upstream /path/to/playbook-checkout --target TARGET_REF --find-base scripts/check.py templates/scripts/check.py
```

This checks the target and snapshots where the template path changed in its history. A rename,
shallow history or a copy adapted before its first commit may leave no match. Consult earlier paths
and commits manually. Treat approximate matches or ambiguous provenance as proposal / open. Ask
the project owner to confirm the base. With no established base, compare manually and leave that
file's provenance unresolved.

After confirming a base, supply a repeatable `--entry PROJECT_PATH TEMPLATE_PATH BASE_REF` option
for each path without a manifest entry. It emits a confirmed base record and the usual comparison.
Pass the same ref as the target and base for newly adopted files to get their initial records.

```sh
python -B /path/to/scripts/playbook_upgrade.py --upstream /path/to/playbook-checkout --target TARGET_REF --entry scripts/check.py templates/scripts/check.py BASE_REF
```

## Split provenance [new]

A recorded or recovered base can be a commit of an earlier playbook repository whose history the
current upstream does not contain. The helper needs the base and the target only as commits in the
`--upstream` checkout; they need no shared history. Do not hand-merge the two trees into a scratch
checkout. Fetch all branches and tags of the earlier repository (a local clone or its URL) into a
separate namespace of the playbook checkout instead:

```sh
git -C /path/to/playbook-checkout fetch --no-tags /path/to/earlier-playbook-repository "+refs/heads/*:refs/earlier/heads/*" "+refs/tags/*:refs/earlier/tags/*"
```

Manifest entries and `--entry` then resolve bases from that history, and the recorded `base_sha256`
still confirms each base. `--find-base` searches only the target's history: for a base in the
fetched history, list candidates with `git -C /path/to/playbook-checkout log --glob=refs/earlier -- templates/PATH`
and compare hashes as above, then pass the confirmed commit with `--entry`. If the earlier repository kept
the template under another path, the helper cannot use that base: compare manually ([Manual fallback](#manual-fallback)). After acceptance the target
entries record target commits, so later upgrades no longer need the earlier history.

## Apply and verify after approval

Recheck the preview if the affected project files changed during review. Apply the selected changes
and resolve conflicts in the project. Keep local gate commands, ratchet
metrics and baseline values, role choices, and project documentation consistent with recorded
decisions. Check for unreplaced template placeholders. Record accepted files using their reported
target entries, retaining earlier entries for deferred files. For a split, record each newly
tracked destination against its confirmed target template. An accepted adaptation can still differ
from the upstream template.

Since 0.6.1 `check_docs.py` fails a backlog expiry cell without a `YYYY-MM-DD` date: add a date to such
entries (a condition may stay next to it) when upgrading. A literal `{{` in a real command is exempted
per line with the marker `placeholder-check: allow`. `check.py` writes `<out-dir>/check.log`
(`check-partial.log` for `--only`); add them to ignored files if the out dir is not ignored already.
Upgrade `check.py` and `gate_shell.py` together: the new `check.py` calls `gate_shell.run(..., log_path=...)`.
Since 0.7.0: the quick profile [new] (`check.py --quick`) runs only steps marked `"quick": True`. The `CONFIGURE` block of
`check.py` is project-owned, so an upgrade does not mark steps: mark the cheap gates and unit tests in the
project's `STEPS` yourself ([08](08-tooling-by-stack.md) shows which), choosing them from the step durations
of a measured full run (08, item 5), not from assumptions. `--quick` without a marked step is a
configuration error (exit 2). A quick run writes `<out-dir>/check-quick.log`; ignore it like `check.log`. Upgrade the role files, briefs
and `PROJECT_RULES.md` together with `check.py`; until the project marks quick steps, it counts as a
project without a quick profile (full gate in phase 4).

Since 0.8.0 [new]: `check.py` has a `PREFLIGHT` list and an optional `"needs"` key per step at the end of its
`CONFIGURE` block; an upgraded copy without them merges in the empty list. Add a check for each service the project's
steps need (e.g. `docker info`) and name it in those steps ([08](08-tooling-by-stack.md), item 6). The optional
`check_moved.py` (consolidation helper) imports `check_docs.py`; copy both into the same folder and track it in the
manifest like other templates.

Since 0.9.0 [new]: out dirs are stable per role, `tmp/gate-<role>` ([02](02-working-method.md#when-the-gate-runs-new)).
Upgrade the briefs and role files and name one out dir per role in the project's briefs; numbered or per-brief
out dirs left in `tmp/` are old output. The optional `clean_tmp.py` (Python 3.12+, run by hand) removes old gate
output under `tmp/gate-*`; it never touches dependency caches or container volumes
([08](08-tooling-by-stack.md#local-gate-output-and-caches-new)). Copy it to `scripts/`, track it in the manifest like
other templates, pass `--heavy` only where the stack file names a heavy sub-directory (today only `maven`), and look at its dry run before the first
`--apply`. To keep the output of an out dir, add a `.keep` marker or move it out of `tmp/gate-*`.

Since 0.9.1 [new]: `check_moved.py` has its own `CONFIGURE` block with `MOVE_GLOBS` (`None` = `DOC_GLOBS` of
`check_docs.py`); documents matching `ARCHIVE_GLOBS` always count as archives. A project that keeps `DOC_GLOBS`
narrow sets `MOVE_GLOBS` to every document a consolidation may touch. The helper now lists changed documents outside
that scope that lost lines as "not checked" (code and config files are ignored) and exits 1, also when no removed line
was checked; output from an older copy is evidence only for files in its `DOC_GLOBS`. The `docker info` preflight
example is now `docker info >/dev/null` ([08](08-tooling-by-stack.md), "How to use", item 6); Windows projects prefix
host Python steps with `PYTHONUTF8=1` (08, "Rules for every stack", item 3, "Windows output encoding").

Since 0.10.0 [new]: reviewer briefs have the fields "Gate logs" (every quick-profile and `--only` log on the diff),
"Evidence already produced" and "Assigned check" ([02](02-working-method.md#when-the-gate-runs-new), step 3). Upgrade
the project's briefs and the adversarial and architecture role files together; no script changes.

Since 0.11.0 [new]: `check.py` accepts an optional `"paths"` list per step (scoped quick profile,
[08](08-tooling-by-stack.md), "How to use", item 7). Merge the template outside `CONFIGURE`; a project without
`"paths"` behaves as before. To use it, add `"paths"` to the quick steps of each area and to the docs step (its documents,
including the handover), list shared build inputs under every step they affect, and record the mapping in an ADR. Scoped runs only skip steps in `--quick`; nothing changes
for the full gate or CI.

When adding `check_docs.py` or upgrading from a copy without `DOC_BUDGETS`, set each `DOC_BUDGETS` entry to the playbook default where the
document is smaller than that default, and to the file's current size (LF bytes) rounded up only where it is larger.
Starting at the current size for a smaller document leaves no room for the next ADR or handover line.
Record one decision that budgets only go down; the numbers live in `check_docs.py` only.
Keep `check_docs.py` unchanged outside its CONFIGURE block so later upgrades merge cleanly. Its size (over the
400-line / 60-line thresholds in the project rules) is a known property of the template; do not refactor the
adopted copy. Add `openspec/changes/archive/**` to `ARCHIVE_GLOBS` if `openspec/` is in `DOC_GLOBS`.
Sub-letter references such as `D11e` are not validated; cite `D11`.
Add the roadmap's `**Status:**` line per milestone only where a status is documented; do not invent statuses.
Check that the ADR heading format and status words match `ADR_HEADING_PATTERN` / `ADR_STATUS_LABEL` / `ADR_STATUS_WORDS`
(an empty label reads "(<date>, <status>)"), otherwise adapt them,
and fix binding files that cite superseded or rejected decisions without their replacement. Lower budgets at each consolidation.

Run the full project gate locally, including the documentation and OpenSpec checks where wired.
Verify failure paths for any changed gate behavior. Follow the normal
[review and handover workflow](02-working-method.md). Review the upgrade diff, then run the
assessment again against the same target to verify which items remain. Commit the accepted file
changes and their manifest records together after the project's review and approval gates.

## Manual fallback

Use the same workflow without the helper. Get the base and target template with
`git show COMMIT:templates/PATH` from the upstream checkout. Compare those with the project file
using a diff or three-way merge tool. Check the upstream template diff for additions and splits.
Keep temporary inputs outside the project. Record confirmed bases, decisions and gate results as
above.
