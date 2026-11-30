# Tooling: Node / TypeScript [new]

Part of the [tooling by stack](../08-tooling-by-stack.md) mapping. Read its "Rules for every stack" first. Status values: *verified in Docker* = run against a sample project with planted problems (gate non-zero on the problem, zero on the clean tree; metric a single number; wired through `scripts/check.py` and `scripts/ratchet.py`); *not executed* = written from tool documentation, check before relying on it.

All commands were run in Docker `node:24` (Node v24.22.3, npm 11.19.1) against a small sample project
(TypeScript, vitest, eslint, prettier, dependency-cruiser, jscpd, knip, esbuild, lodash) with planted problems.
Each gate exited 0 on the clean tree and non-zero on its planted problem. Each metric printed one number, and the
metrics were run through `ratchet.py` (init, check ok, worse, tighten) and the gates through `check.py`
(clean = all passed, planted = the right gates FAILED). Tool versions below are exact devDependencies
(`npm install --save-exact`); `npx tool@x.y.z` uses the local install when the version matches (no download seen).

## Table

| Gate | Tool (pinned version) | Gate command | Metric command | Status |
| --- | --- | --- | --- | --- |
| Format | prettier 3.10.1 | `npx prettier@3.10.1 --check .` | `node scripts/metric.mjs format-files` (files prettier would change) | verified in Docker, node v24.22.3 |
| Lint | eslint 10.15.0 + typescript-eslint 8.73.0 + @eslint/js 10.0.1 | `npx eslint@10.15.0 . --max-warnings 0` | `node scripts/metric.mjs lint-warnings` (warnings from `eslint -f json`, size rules excluded) | verified in Docker, node v24.22.3 |
| Types | typescript 6.0.3 | `npx -p typescript@6.0.3 tsc --noEmit` | none worth ratcheting (a type error is binary under `strict`); use the gate | verified in Docker, node v24.22.3 (exit 2 on a type error) |
| Tests + coverage | vitest 5.1.1 + @vitest/coverage-v8 5.1.1 | `npx vitest@5.1.1 run --coverage` (fails on a failing test and on `coverage.thresholds`) | `node scripts/metric.mjs coverage-pct` (line coverage %, `"better": "higher"`) | verified in Docker, node v24.22.3 |
| Import cycles and boundaries | dependency-cruiser 18.8.0 | `npx -p dependency-cruiser@18.8.0 depcruise src -c .dependency-cruiser.cjs` | `node scripts/metric.mjs arch-violations` (all rule violations); `node scripts/metric.mjs import-cycles` (only `no-circular`) | verified in Docker, node v24.22.3 |
| Duplicates | jscpd 5.4.3 (language-agnostic) | `npx jscpd@5.4.3` (config `.jscpd.json`, `"threshold": 0`) | `node scripts/metric.mjs duplicated-lines` (`statistics.total.duplicatedLines` from the JSON report) | verified in Docker, node v24.22.3 |
| Complexity / size | eslint core rules `complexity`, `max-lines`, `max-lines-per-function` (part of the lint gate) | same as Lint (rules set to `warn`, so `--max-warnings 0` fails on them) | `node scripts/metric.mjs size-violations` (count of those rule ids in `eslint -f json`) | verified in Docker, node v24.22.3 |
| Unused code | knip 6.47.0 | `npx knip@6.47.0` | `node scripts/metric.mjs unused-code` (unused files + dependencies + exports + types from `--reporter json`) | verified in Docker, node v24.22.3 |
| Dependency audit | npm audit (npm 11.19.1) | `npm audit --audit-level=high` | `node scripts/metric.mjs audit-vulns` (`metadata.vulnerabilities.total` from `npm audit --json`) | verified in Docker, node v24.22.3 (needs network and a lockfile) |
| Licence check | license-checker-rseidelsohn 4.4.2 | `node scripts/metric.mjs licence-violations --max 0` (raw form: `npx license-checker-rseidelsohn@4.4.2 --production --excludePrivatePackages --onlyAllow "MIT;ISC;BSD-2-Clause;BSD-3-Clause;Apache-2.0"`) | `node scripts/metric.mjs licence-violations` | verified in Docker, node v24.22.3 (both forms exit 1 on a CC-BY-4.0 package) |
| Build | esbuild 0.28.2 | `npm run build` | see bundle size | verified in Docker, node v24.22.3 |
| Bundle size budget | esbuild 0.28.2 + file size | `node scripts/metric.mjs bundle-kb --max 30` (exit 1 when over the budget) | `node scripts/metric.mjs bundle-kb` (KB of `dist/cli.js`, 1 decimal) | verified in Docker, node v24.22.3 |
| Secret scan | gitleaks | see [secret-scan.md](secret-scan.md) | see that file | verified there (stack independent) |
| Other Node image | `node:lts` (v26.13.1 locally) | all of the above | all of the above | not executed: only `node:24` was used |

Observed behaviour on planted problems (clean tree: every gate exit 0):

| Planted problem | Gate exit | Metric clean -> planted |
| --- | --- | --- |
| badly formatted line | prettier 1 | format-files 0 -> 1 |
| unused local variable | eslint 1 | lint-warnings 0 -> 1 |
| type error | tsc 2 | none |
| failing test | vitest 1 | coverage-pct: no coverage file, helper exits 2, ratchet exits 2 (never read as 0) |
| low coverage (untested function) | vitest 1 (threshold 80) | coverage-pct 100 -> 50 |
| import cycle a <-> b | depcruise 1 | import-cycles 0 -> 1, arch-violations 0 -> 1 |
| core imports shell | depcruise 1 | arch-violations 0 -> 1 |
| shell imports `core/pricing` instead of `core` | depcruise 1 | arch-violations 0 -> 1 |
| 14 duplicated lines | jscpd 1 | duplicated-lines 0 -> 14 |
| 12-branch function | eslint 1 | size-violations 0 -> 1 |
| unused export | knip 1 | unused-code 0 -> 1 |
| lodash 4.17.15 | npm audit 1 | audit-vulns 3 -> 4 (the 3 moderate ones come from the dev toolchain, see gotchas) |
| CC-BY-4.0 package (caniuse-lite) | licence 1 | licence-violations 0 -> 1 |
| `import _ from "lodash"` | budget 1 | bundle-kb 20.7 -> 72.3 |

## Blocks for the templates

check.py (order from docs/04, cheap first). All steps except `ratchet` ran through check.py in Docker: clean tree = all
passed, tree with warn + cycle + duplicate + unused export + vulnerable lodash = FAILED: lint, arch, dup, unused,
audit. The `ratchet` step was tested separately with ratchet.py.

```python
STEPS = [
    {"name": "format",  "command": "npx prettier@3.10.1 --check .", "quick": True},
    {"name": "lint",    "command": "npx eslint@10.15.0 . --max-warnings 0", "quick": True},
    {"name": "types",   "command": "npx -p typescript@6.0.3 tsc --noEmit", "quick": True},
    {"name": "arch",    "command": "npx -p dependency-cruiser@18.8.0 depcruise src -c .dependency-cruiser.cjs", "quick": True},
    {"name": "test",    "command": "npx vitest@5.1.1 run --coverage", "quick": True},
    {"name": "dup",     "command": "npx jscpd@5.4.3", "quick": True},
    {"name": "unused",  "command": "npx knip@6.47.0", "quick": True},
    {"name": "build",   "command": "npm run build"},
    {"name": "budget",  "command": "node scripts/metric.mjs bundle-kb --max 30"},
    {"name": "ratchet", "command": "python scripts/ratchet.py check"},
    {"name": "audit",   "command": "npm audit --audit-level=high"},
    {"name": "licence", "command": "node scripts/metric.mjs licence-violations --max 0"},
]
```

ratchet.py. All eleven metrics ran through ratchet.py: init, check ok, check with worse values (exit 1, tighten
refused), check with better values (ok, "improved"), tighten (baseline lowered), and a failing measurement (exit 2).
The name `core_coverage_pct` and the `bundle_kb` tolerance are the only edits to the verified list (the verified name was
`coverage_pct`); `bundle_kb` moved 20.7 -> 21.1 KB when a few lines were added, so a small tolerance is sensible for it.
Keep tolerance 0 for counts.

```python
METRICS = [
    {"name": "format_files",       "command": "node scripts/metric.mjs format-files"},
    {"name": "lint_warnings",      "command": "node scripts/metric.mjs lint-warnings"},
    {"name": "size_violations",    "command": "node scripts/metric.mjs size-violations"},
    {"name": "core_coverage_pct",  "command": "node scripts/metric.mjs coverage-pct", "better": "higher"},
    {"name": "arch_violations",    "command": "node scripts/metric.mjs arch-violations"},
    {"name": "import_cycles",      "command": "node scripts/metric.mjs import-cycles"},
    {"name": "duplicated_lines",   "command": "node scripts/metric.mjs duplicated-lines"},
    {"name": "unused_code",        "command": "node scripts/metric.mjs unused-code"},
    {"name": "audit_vulns",        "command": "node scripts/metric.mjs audit-vulns"},
    {"name": "licence_violations", "command": "node scripts/metric.mjs licence-violations"},
    {"name": "bundle_kb",          "command": "node scripts/metric.mjs bundle-kb", "tolerance": 2},
]
```

`scripts/metric.mjs` is the helper behind every metric (Node only, no dependencies). It is the verified file, except that
the final `any` exit-code handling for depcruise was re-verified only on the arch/cycle/boundary/deep cases:

```js
#!/usr/bin/env node
// scripts/metric.mjs <name>  ->  prints ONE number on stdout (for scripts/ratchet.py).
// If the underlying tool fails in an unexpected way it prints nothing to stdout and exits 2,
// so the ratchet fails instead of reading a fake 0.
import { spawnSync } from "node:child_process";
import { readFileSync, rmSync, statSync } from "node:fs";

const name = process.argv[2];
const ALLOWED_LICENSES = ["MIT", "ISC", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0"];
const SIZE_RULES = new Set(["complexity", "max-lines", "max-lines-per-function"]);

function die(msg) {
  console.error(`metric ${name}: ${msg}`);
  process.exit(2);
}
function run(cmd, okCodes = [0]) {
  const r = spawnSync(cmd, { shell: true, encoding: "utf8", maxBuffer: 1 << 28 });
  if (okCodes !== "any" && !okCodes.includes(r.status))
    die(`'${cmd}' exited ${r.status}: ${(r.stderr || r.stdout).slice(0, 300)}`);
  return r.stdout;
}
function runJson(cmd, okCodes) {
  try {
    return JSON.parse(run(cmd, okCodes));
  } catch (e) {
    return die(`no JSON from '${cmd}': ${e.message.slice(0, 200)}`);
  }
}
function readJson(path) {
  try {
    return JSON.parse(readFileSync(path, "utf8"));
  } catch (e) {
    return die(`cannot read ${path}: ${e.message.slice(0, 200)}`);
  }
}
const eslintMessages = () =>
  runJson("npx eslint@10.15.0 . -f json", [0, 1]).flatMap((f) => f.messages);

const metrics = {
  // files that prettier would change
  "format-files": () => {
    const out = run("npx prettier@3.10.1 --list-different .", [0, 1]);
    return out.split("\n").filter((l) => l.trim()).length;
  },
  // eslint warnings, without the size/complexity rules (those have their own metric)
  "lint-warnings": () =>
    eslintMessages().filter((m) => m.severity === 1 && !SIZE_RULES.has(m.ruleId)).length,
  // eslint complexity / max-lines / max-lines-per-function findings
  "size-violations": () => eslintMessages().filter((m) => SIZE_RULES.has(m.ruleId)).length,
  // line coverage percent of the paths in vitest.config.ts coverage.include
  "coverage-pct": () => {
    rmSync("coverage/coverage-summary.json", { force: true });
    run("npx vitest@5.1.1 run --coverage --coverage.reporter=json-summary", [0, 1]);
    return readJson("coverage/coverage-summary.json").total.lines.pct;
  },
  // dependency-cruiser: all rule violations (cycles, boundaries); exits non-zero on errors
  "arch-violations": () => {
    const s = runJson(
      "npx -p dependency-cruiser@18.8.0 depcruise src -c .dependency-cruiser.cjs -T json",
      "any", // depcruise exits with the number of errors
    ).summary;
    return s.error + s.warn;
  },
  // dependency-cruiser: only the no-circular violations
  "import-cycles": () => {
    const s = runJson(
      "npx -p dependency-cruiser@18.8.0 depcruise src -c .dependency-cruiser.cjs -T json",
      "any", // depcruise exits with the number of errors
    ).summary;
    return s.violations.filter((v) => v.rule.name === "no-circular").length;
  },
  // jscpd: duplicated lines (config in .jscpd.json)
  "duplicated-lines": () => {
    rmSync("report/jscpd-report.json", { force: true });
    run("npx jscpd@5.4.3 --silent", [0, 1]);
    return readJson("report/jscpd-report.json").statistics.total.duplicatedLines;
  },
  // knip: unused files + unused dependencies/exports/types
  "unused-code": () => {
    const r = runJson("npx knip@6.47.0 --reporter json", [0, 1]);
    const files = (r.files || []).length;
    const issues = (r.issues || []).reduce(
      (n, i) =>
        n +
        Object.values(i)
          .filter(Array.isArray)
          .reduce((m, a) => m + a.length, 0),
      0,
    );
    return files + issues;
  },
  // npm audit: vulnerabilities of all severities (needs network + package-lock.json)
  "audit-vulns": () => {
    const r = runJson("npm audit --json", [0, 1]);
    if (!r.metadata)
      die(`npm audit reported no metadata: ${JSON.stringify(r.error || r).slice(0, 200)}`);
    return r.metadata.vulnerabilities.total;
  },
  // production packages whose licence is not in ALLOWED_LICENSES
  "licence-violations": () => {
    const pkgs = runJson(
      "npx license-checker-rseidelsohn@4.4.2 --production --excludePrivatePackages --json",
    );
    return Object.values(pkgs).filter((p) => !ALLOWED_LICENSES.includes(p.licenses)).length;
  },
  // size of the production bundle in KB (1 decimal)
  "bundle-kb": () => {
    run("npm run build");
    return Math.round((statSync("dist/cli.js").size / 1024) * 10) / 10;
  },
};

if (!metrics[name]) die(`unknown metric; known: ${Object.keys(metrics).join(", ")}`);
const value = metrics[name]();
console.log(value);
// optional budget gate: node scripts/metric.mjs bundle-kb --max 30  (exit 1 when over)
const max = process.argv.indexOf("--max");
if (max > 0 && value > Number(process.argv[max + 1])) process.exit(1);
```

Why a helper instead of shell pipes such as `eslint -f json | node -e ...`: a pipeline hides the exit code of the tool
(a crashed tool prints nothing and could be read as 0), `node -e` quoting is easy to get wrong across shells, and the helper
fails loudly (exit 2, no stdout) when the tool or its JSON output is missing. The ratchet then reports a failed
measurement instead of a fake zero.

## Config snippets and gotchas

`.dependency-cruiser.cjs` (rule "core imports nothing from shell", plus cycles and the public-surface rule):

```js
/** @type {import('dependency-cruiser').IConfiguration} */
module.exports = {
  forbidden: [
    { name: "no-circular", severity: "error", from: {}, to: { circular: true } },
    {
      name: "core-imports-nothing-from-shell",
      severity: "error",
      from: { path: "^src/core" },
      to: { path: "^src/shell" },
    },
    {
      name: "no-deep-core-import",
      severity: "error",
      from: { pathNot: "^src/core" },
      to: { path: "^src/core/", pathNot: "^src/core/index[.]ts$" },
    },
  ],
  options: {
    tsPreCompilationDeps: true,
    tsConfig: { fileName: "tsconfig.json" },
    doNotFollow: { path: "node_modules" },
  },
};
```

`eslint.config.js` (flat config; size rules as `warn` so they can be counted):

```js
import js from "@eslint/js";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "coverage", "report", "node_modules", "**/*.cjs"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["scripts/**/*.mjs"],
    languageOptions: { globals: { process: "readonly", console: "readonly" } },
  },
  {
    files: ["src/**/*.ts"],
    rules: {
      "@typescript-eslint/no-unused-vars": "warn",
      complexity: ["warn", 10],
      "max-lines": ["warn", { max: 400, skipBlankLines: true, skipComments: true }],
      "max-lines-per-function": ["warn", { max: 60, skipBlankLines: true, skipComments: true }],
    },
  },
);
```

`vitest.config.ts` (the threshold makes the test gate fail on low coverage; `include` limits the metric to the core):

```ts
import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["test/**/*.test.ts"],
    coverage: { provider: "v8", include: ["src/core/**/*.ts"], thresholds: { lines: 80 } },
  },
});
```

`.jscpd.json`: `{"path": ["src"], "minLines": 5, "minTokens": 50, "threshold": 0, "reporters": ["console", "json"], "output": "report", "gitignore": true}`

`knip.json`: `{"project": ["src/**/*.ts"], "ignoreDependencies": ["jscpd", "license-checker-rseidelsohn", "prettier"]}`
(CLI-only tools are otherwise reported as unused devDependencies; knip found the entry point from the `build` script.)

Gotchas actually hit:

- npm installed typescript 6.0.3, not 7.0.2 (the latest at the time), because typescript-eslint 8.73.0 limits its peer range. Pin the version the install gives you and use the same version in `npx -p typescript@x.y.z`; a mismatch makes npx download a second copy.
- The package behind the `depcruise` binary is `dependency-cruiser`; `npx depcruise@18.8.0` fails (it asks for a package called depcruise). Use `npx -p dependency-cruiser@18.8.0 depcruise ...`. Same pattern for `tsc` (`-p typescript@x`).
- depcruise exits with the NUMBER of error violations (1 for one violation). The metric helper therefore accepts any exit code and reads the JSON `summary`. A cycle a <-> b counted as ONE `no-circular` violation.
- `npm audit` exits 1 also with `--json`; the JSON is still on stdout. Offline or registry errors give `{"error": ...}` without `metadata`; the helper treats that as a failed measurement.
- `npm audit` also scans devDependencies. With license-checker-rseidelsohn 5.0.1 the clean tree showed 19 moderate findings (transitive glob/minimatch); with 4.4.2 it showed 3 moderate. `npm audit --omit=dev` printed "found 0 vulnerabilities". The gate `--audit-level=high` passed in all cases; the `audit_vulns` baseline was 3 and went to 4 with the planted lodash 4.17.15 (one more finding). To count only shipped dependencies, use `npm audit --omit=dev --json` in the helper (not run as a metric).
- eslint lints every file it finds, including `.dependency-cruiser.cjs` (no-undef on `module`) and your own scripts (no-undef on `process`, `console`). Ignore `**/*.cjs` and declare the globals as in the config above.
- eslint exit code is 1 for errors, and for warnings only with `--max-warnings 0`. For the metric, run `eslint -f json` and accept exit 0 or 1; the JSON lists errors (severity 2) and warnings (severity 1).
- Size and complexity thresholds are plain eslint rules; there is no separate tool. Setting them to `warn` gives a count for the ratchet while `--max-warnings 0` still fails the gate. The helper excludes them from `lint-warnings` so they are not counted twice.
- vitest: with a failing test no coverage file is written (default `reportOnFailure: false`), so `coverage-pct` fails loudly (exit 2) instead of reporting a stale number; the helper deletes the old summary first. Set `coverage.include`, otherwise only files imported by tests are measured; a re-export-only `index.ts` shows 0 statements.
- jscpd exits 1 as soon as duplication exceeds `threshold` (percent, 0 here); the metric uses the absolute `duplicatedLines`. It writes `report/jscpd-report.json`; add `report` to `.gitignore` and `.prettierignore`. It supports many languages, so one config can serve a polyglot repo.
- knip counts unused files as well as exports; a type that is only re-exported (`export type { Item }`) but never imported was reported too.
- `license-checker-rseidelsohn --onlyAllow` fails on the root package when it has no `license` field ("UNLICENSED"); use `--excludePrivatePackages` (with `"private": true`) or set the field. Use `--production` to skip dev tooling. SPDX expressions such as `(MIT OR GPL-3.0)` do not match the allowlist as written; decide per package.
- prettier `--check` prints no number on success; the metric uses `--list-different` (one path per line, exit 1 when files differ).
- npm 11 prints "install-scripts ... not yet covered by allowScripts" for esbuild; the build still worked. Review with `npm install-scripts ls`.
- `check.py` and `ratchet.py` run commands in a POSIX `sh` on every OS (`scripts/gate_shell.py`), so single-quoted shell snippets work on Windows too; the helper script stays because pipes hide exit codes. In the Docker test of this stack the wrapper was `docker exec <container> sh -c "cd /p/proj && <command>"` (double quotes).
- Some planted files were not prettier-clean, so the format gate also failed in those runs; this is a side effect of the test data, not a tool quirk.
- Gate runtime on the sample project: about 1 second per tool; the full matrix (14 variants x 10 gates x 11 metrics) took roughly 15 minutes mostly due to repeated `npx` startup and `npm audit` round trips.

## Docker invocation pattern

One-shot and reproducible (verified with `npm ci`, prettier, eslint, tsc, vitest with coverage and the bundle metric: all
passed on the clean tree in about 13 seconds). Sources are bind-mounted; `node_modules` lives in a named volume so
Linux binaries never touch the Windows tree and installs stay fast.

```sh
MSYS_NO_PATHCONV=1 docker run --rm \
  -v "$(pwd -W):/work" -v myproj_node_modules:/work/node_modules -w /work \
  node:24 sh -c 'npm ci && npx prettier@3.10.1 --check . && npx eslint@10.15.0 . --max-warnings 0'
```

Git Bash on Windows needs `MSYS_NO_PATHCONV=1` and `$(pwd -W)` for the mount. `node:24` was Node v24.22.3 here; print
`node --version` in the gate output and pin the exact tag (for example `node:24.22.3`) in CI. Running `check.py` itself
inside the container (the Debian `node:24` image ships python3) was not executed: the verified `check.py` and
`ratchet.py` runs used host Python 3.12.10 with each command wrapped as `docker exec <container> sh -c "cd /p/proj && ..."`
on a container filesystem copy of the project. `npm ci`, `npm audit` and the first `npx` of a not-yet-installed version
need network access.
