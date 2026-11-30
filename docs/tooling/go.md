# Tooling: Go [new]

Part of the [tooling by stack](../08-tooling-by-stack.md) mapping. Read its "Rules for every stack" first. Status values: *verified in Docker* = run against a sample project with planted problems (gate non-zero on the problem, zero on the clean tree; metric a single number; wired through `scripts/check.py` and `scripts/ratchet.py`); *not executed* = written from tool documentation, check before relying on it.

Verified in Docker with `golang:1.26` (go1.26.9 linux/amd64) on a tiny module (`internal/core`, `internal/shell`, `cmd/app`, tests) with planted problems: gofmt violation, vet finding, errcheck finding, failing test, forbidden import, import cycle, complexity 13, duplicated block, unused function, vulnerable `golang.org/x/text@v0.3.7` that is actually called. Every gate below was run on the clean module (exit 0) and on the module with the matching planted problem (non-zero exit). Every metric printed one clean number on clean and a worse number on the planted problem. All commands run from the module root.

## Tools (pinned)

| Tool | Version | Install |
| --- | --- | --- |
| Go toolchain | go1.26.9 | image `golang:1.26` |
| golangci-lint | v2.15.0 (v2 config format) | `go install github.com/golangci/golangci-lint/v2/cmd/golangci-lint@v2.15.0` |
| gocyclo | v0.6.0 | `go install github.com/fzipp/gocyclo/cmd/gocyclo@v0.6.0` |
| govulncheck | v1.10.0 | `go install golang.org/x/vuln/cmd/govulncheck@v1.10.0` |
| goimports | golang.org/x/tools v0.53.0 | `go install golang.org/x/tools/cmd/goimports@v0.53.0` |
| staticcheck | 2026.2.2 (0.8.2) | `go install honnef.co/go/tools/cmd/staticcheck@v0.8.2` |
| go-licenses | v1.6.0 | `go install github.com/google/go-licenses@v1.6.0` |

## Gate table

| Gate (docs/03) | Tool | Gate command (non-zero = fail) | Metric command (prints ONE number) | Status |
| --- | --- | --- | --- | --- |
| Format | gofmt (goimports optional) | `test -z "$(gofmt -l .)"` ; goimports variant: `test -z "$(goimports -l .)"` | `out=$(gofmt -l .) \|\| exit 2; printf '%s' "$out" \| grep -c . \|\| true` (files needing format) | verified in Docker, go1.26.9 |
| Lint | go vet | `go vet ./...` | `go vet ./... 2>&1 \| grep -c '\.go:[0-9]' \|\| true` | verified in Docker, go1.26.9 |
| Lint | golangci-lint v2.15.0 | `golangci-lint run ./...` | `golangci-lint run --output.text.path=/dev/null --output.json.path=/tmp/l.json ./... >/dev/null; rc=$?; [ $rc -le 1 ] \|\| exit $rc; grep -o '"FromLinter"' /tmp/l.json \| wc -l` (all enabled linters and formatters) | verified in Docker, go1.26.9 |
| Types / build | go build | `go build ./...` | none (a build error is a gate failure) | verified in Docker, go1.26.9 |
| Tests | go test | `go test ./...` | none (use coverage) | verified in Docker, go1.26.9 |
| Coverage | go test -coverprofile + go tool cover | `go test -cover ./...` (prints, never fails by itself; the ratchet is the gate) | `go test -coverprofile=/tmp/c.out ./... >/dev/null && go tool cover -func=/tmp/c.out \| tail -n 1 \| awk '{print $NF}' \| tr -d '%'` (total %, `"better":"higher"`; clean sample printed `84.6`) | verified in Docker, go1.26.9 |
| Import boundaries | depguard inside golangci-lint (config below) | `golangci-lint run --enable-only=depguard ./...` | `golangci-lint run --enable-only=depguard --output.text.path=/dev/null --output.json.path=/tmp/l.json ./... >/dev/null; rc=$?; [ $rc -le 1 ] \|\| exit $rc; grep -o '"FromLinter"' /tmp/l.json \| wc -l` | verified in Docker, go1.26.9 |
| Import boundaries (no linter alternative) | plain shell check on `go list -deps` | `deps=$(go list -deps ./internal/core) && ! echo "$deps" \| grep -q '^example.com/app/internal/shell$'` | `deps=$(go list -deps ./internal/core) \|\| exit 2; echo "$deps" \| grep -c '^example.com/app/internal/shell$' \|\| true` | verified in Docker, go1.26.9 |
| Import boundaries (go-arch-lint) | go-arch-lint | not applicable | not applicable | not executed: depguard and the `go list` check were enough; go-arch-lint was not tried |
| Cycles | the Go compiler (`go build`, `go list`) rejects cycles with "import cycle not allowed" | `go build ./...` | `go list ./... 2>&1 \| grep -c 'import cycle' \|\| true` | verified in Docker, go1.26.9 |
| Complexity | gocyclo v0.6.0 (exits 1 when something is over N) | `test -z "$(gocyclo -over 10 .)"` | `out=$(gocyclo -over 10 .); [ $? -le 1 ] \|\| exit 2; printf '%s' "$out" \| grep -c . \|\| true` | verified in Docker, go1.26.9 |
| Complexity (alt) | golangci-lint gocyclo (`min-complexity: 10` in config) | covered by `golangci-lint run ./...` | covered by the golangci-lint count | verified in Docker, go1.26.9 |
| Duplicates | dupl via golangci-lint (`threshold: 50`) | `golangci-lint run --enable-only=dupl ./...` | `golangci-lint run --enable-only=dupl --output.text.path=/dev/null --output.json.path=/tmp/l.json ./... >/dev/null; rc=$?; [ $rc -le 1 ] \|\| exit $rc; grep -o '"FromLinter"' /tmp/l.json \| wc -l` (counts both halves of a pair: one duplicate pair prints 2) | verified in Docker, go1.26.9 |
| Duplicates (jscpd) | jscpd | not applicable | not applicable | not executed: dupl was enough for Go |
| Unused code | unused via golangci-lint | `golangci-lint run --enable-only=unused ./...` | `golangci-lint run --enable-only=unused --output.text.path=/dev/null --output.json.path=/tmp/l.json ./... >/dev/null; rc=$?; [ $rc -le 1 ] \|\| exit $rc; grep -o '"FromLinter"' /tmp/l.json \| wc -l` | verified in Docker, go1.26.9 |
| Unused code (alt) | staticcheck 2026.2.2 (reports U1000, plus its other checks) | `staticcheck ./...` | `staticcheck ./... \| wc -l` | verified in Docker, go1.26.9 |
| Dependency audit | govulncheck v1.10.0 (needs network to vuln.go.dev; exit 3 = called vulnerability) | `govulncheck ./...` | `out=$(govulncheck ./...); rc=$?; [ $rc -eq 0 ] \|\| [ $rc -eq 3 ] \|\| exit $rc; echo "$out" \| grep -c '^Vulnerability #' \|\| true` (vulnerabilities your code actually calls) | verified in Docker, go1.26.9 |
| Licence check (optional) | go-licenses v1.6.0 | `go-licenses check ./... --ignore example.com/app --allowed_licenses=MIT,Apache-2.0,BSD-2-Clause,BSD-3-Clause,ISC` | `go-licenses check ./... --ignore example.com/app --allowed_licenses=MIT,Apache-2.0,BSD-2-Clause,BSD-3-Clause,ISC 2>&1 \| grep -c 'Not allowed license' \|\| true` | verified in Docker, go1.26.9 (clean exit 0; with `--allowed_licenses=MIT` it exits 1 on x/text BSD-3-Clause; metric tested only on clean = 0) |
| Binary size KB | go build + wc | none | `go build -trimpath -ldflags='-s -w' -o /tmp/app ./cmd/app && echo $(( $(wc -c < /tmp/app) / 1024 ))` (clean sample `1764`, identical on two runs; importing net/http gave `3632`) | verified in Docker, go1.26.9 |
| golangci-lint v1 syntax | golangci-lint v1.x | not applicable | not applicable | not executed: only v2.15.0 was run |

## check.py and ratchet.py blocks

Both were run through the real templates (commands wrapped in `docker run`). Results are in the next section.

```python
# scripts/check.py
STEPS = [
    {"name": "format",      "command": 'test -z "$(gofmt -l .)"', "quick": True},
    {"name": "vet",         "command": "go vet ./...", "quick": True},
    {"name": "lint",        "command": "golangci-lint run ./...", "quick": True},  # also gocyclo, dupl, unused, depguard (see .golangci.yml)
    {"name": "build",       "command": "go build ./..."},                          # the compiler also rejects import cycles
    {"name": "arch",        "command": "golangci-lint run --enable-only=depguard ./...", "quick": True},
    {"name": "cyclo",       "command": 'test -z "$(gocyclo -over 10 .)"', "quick": True},
    {"name": "staticcheck", "command": "staticcheck ./...", "quick": True},
    {"name": "test",        "command": "go test -cover ./...", "quick": True},
    {"name": "ratchet",     "command": "python scripts/ratchet.py check"},
    {"name": "audit",       "command": "govulncheck ./..."},
    {"name": "licences",    "command": "go-licenses check ./... --ignore example.com/app --allowed_licenses=MIT,Apache-2.0,BSD-2-Clause,BSD-3-Clause,ISC"},
]
```

(The `ratchet` step was not part of the Docker check.py run; ratchet.py was run separately. The other ten steps were run exactly as listed, except `go test -cover ./...` was run as `go test ./...`.)

```python
# scripts/ratchet.py
METRICS = [
    {"name": "go_fmt_files",       "command": "out=$(gofmt -l .) || exit 2; printf '%s' \"$out\" | grep -c . || true"},
    {"name": "go_vet_issues",      "command": "go vet ./... 2>&1 | grep -c '\\.go:[0-9]' || true"},
    {"name": "go_lint_issues",     "command": "golangci-lint run --output.text.path=/dev/null --output.json.path=/tmp/l.json ./... >/dev/null; rc=$?; [ $rc -le 1 ] || exit $rc; grep -o '\"FromLinter\"' /tmp/l.json | wc -l"},
    {"name": "go_coverage_pct",    "command": "go test -coverprofile=/tmp/c.out ./... >/dev/null && go tool cover -func=/tmp/c.out | tail -n 1 | awk '{print $NF}' | tr -d '%'", "better": "higher"},
    {"name": "go_binary_kb",       "command": "go build -trimpath -ldflags='-s -w' -o /tmp/app ./cmd/app && echo $(( $(wc -c < /tmp/app) / 1024 ))", "tolerance": 2},
    {"name": "go_arch_violations", "command": "golangci-lint run --enable-only=depguard --output.text.path=/dev/null --output.json.path=/tmp/l.json ./... >/dev/null; rc=$?; [ $rc -le 1 ] || exit $rc; grep -o '\"FromLinter\"' /tmp/l.json | wc -l"},
    {"name": "go_import_cycles",   "command": "go list ./... 2>&1 | grep -c 'import cycle' || true"},
    {"name": "go_cyclo_over10",    "command": "out=$(gocyclo -over 10 .); [ $? -le 1 ] || exit 2; printf '%s' \"$out\" | grep -c . || true"},
    {"name": "go_dupl_issues",     "command": "golangci-lint run --enable-only=dupl --output.text.path=/dev/null --output.json.path=/tmp/l.json ./... >/dev/null; rc=$?; [ $rc -le 1 ] || exit $rc; grep -o '\"FromLinter\"' /tmp/l.json | wc -l"},
    {"name": "go_unused",          "command": "golangci-lint run --enable-only=unused --output.text.path=/dev/null --output.json.path=/tmp/l.json ./... >/dev/null; rc=$?; [ $rc -le 1 ] || exit $rc; grep -o '\"FromLinter\"' /tmp/l.json | wc -l"},
    {"name": "go_vulns_called",    "command": "out=$(govulncheck ./...); rc=$?; [ $rc -eq 0 ] || [ $rc -eq 3 ] || exit $rc; echo \"$out\" | grep -c '^Vulnerability #' || true"},
]
```

(The verified run used `tolerance` 0 for `go_binary_kb`, plus a `go_licence_bad` metric. `tolerance: 2` is a suggestion, not tested. The metric `go_lint_issues` also counts gofmt/goimports, gocyclo, dupl, unused, depguard issues, so it double counts what the dedicated metrics count. Keep it as the total, or keep only the dedicated ones.)

## Verification results

Gate matrix with `check.py` (each planted problem on its own copy of the clean module; FAILED lists are the steps that went red; the clean module: "all gates passed"):

| Planted problem | Steps that failed |
| --- | --- |
| gofmt violation | format, lint (gofmt) |
| vet finding (Printf verb mismatch) | vet, lint (govet), staticcheck, test (go test runs vet) |
| errcheck finding | lint |
| failing test | test |
| core imports shell, no cycle | lint, arch, test (the shell test failed because the planted change rewrote shell.go; the build itself was green) |
| core imports net/http | lint, arch, audit (stdlib vulnerability in go1.26.9 found as "called"; see gotchas) |
| import cycle core <-> shell | vet, lint, build, arch, staticcheck, test, audit, licences (everything that loads packages) |
| complexity 13 | lint (gocyclo), cyclo |
| duplicated block | lint (dupl) |
| unused function | lint (unused), staticcheck |
| vulnerable x/text@v0.3.7 (called) | audit (exit 3) |

Ratchet (ratchet.py): `init` on clean froze 12 values. `check` on clean: `ratchet: ok`. On planted modules `check` printed `WORSE` for the matching metric (fmt 0 to 1, cyclo 0 to 1, dupl 0 to 2, unused 0 to 1, binary 1764 to 3632, vulns 0 to 1, arch 0 to 1, coverage 84.6 to lower) and exited 1. When the build, vet or tests were broken (vet, failing test, cycle), the coverage metric command exited non-zero with no number and ratchet exited 2 (gate failed, never treated as 0). `tighten`: baseline built on the unused-plant module, `check` on clean printed `better` for lint, coverage, unused; `tighten` wrote "3 tightened"; next `check` ok; `tighten` while on the planted module refused ("refusing to tighten while worse"). Not run through the ratchet: the `go list` boundary metric and the staticcheck metric (they were run directly).

## Gotchas

1. golangci-lint v2 config (`.golangci.yml`). v2 needs `version: "2"`; formatters (gofmt, goimports) are configured under `formatters:`, not `linters:`.

```yaml
version: "2"
linters:
  default: none
  enable: [govet, errcheck, staticcheck, unused, ineffassign, gocyclo, dupl, depguard]
  settings:
    gocyclo:
      min-complexity: 10
    dupl:
      threshold: 50
    depguard:
      rules:
        core-is-pure:
          files:
            - "**/internal/core/**"
          deny:
            - pkg: example.com/app/internal/shell
              desc: core must not import shell (dependencies point inward)
            - pkg: net/http
              desc: core must stay free of I/O
            - pkg: os
              desc: core must stay free of I/O
formatters:
  enable: [gofmt, goimports]
```

   Verified output: `import 'example.com/app/internal/shell' is not allowed from list 'core-is-pure': core must not import shell (dependencies point inward) (depguard)`. Without a `files` filter the rule applies to every package (and by default `list-mode` is non-strict, so only the denied entries are blocked).
2. v1 vs v2 (v1 not executed). v2 flags verified: `--output.json.path=PATH` (or `stdout`) and `--output.text.path=/dev/null`; `--enable-only=LINTER`. In v1 the equivalents are `--out-format json`, `--disable-all --enable LINTER`, and gofmt/goimports are linters. Do not copy v1 flags into a v2 setup.
3. Use `--enable-only=X` for per-linter gates and metrics. `--enable=X` adds to the config's `linters.enable` list and `--default=none` does not remove it (seen: a per-linter count also counted errcheck). `--enable-only` does exclude the config's formatters: `--enable-only=dupl` and `--enable-only=unused` on a gofmt-dirty module counted 0.
4. golangci-lint exit codes: 1 = issues found, 7 = load error (e.g. wrong working directory), and in a load error the text summary still says "0 issues." A metric that only greps the summary would print a false 0. The metric commands above accept exit 0 or 1 only and exit with the tool's code otherwise (ratchet then fails the gate).
5. An import cycle is seen by the compiler first. `go build ./...`, `go vet ./...`, `go test ./...` fail with "import cycle not allowed", `golangci-lint` reports it as `typecheck` issues (depguard does not even get to run), and `go list -deps` exits 1 with the same message. A plain `go list -deps ... | grep` boundary check must capture `go list`'s exit code first (as in the command above); the naive `test -z "$(go list -deps ./internal/core | grep shell)"` is a false green on a cycle (verified).
6. Cycle metric: `go list ./... 2>&1 | grep -c 'import cycle'` printed 1 for the planted cycle and 0 on clean. It is a count of error lines, not of cycles; use it only as a "must stay 0" metric.
7. govulncheck: text mode exits 3 when your code calls a vulnerable symbol; `-format json` always exits 0, so use text mode for the gate. Findings in modules you only require (not called) do not fail the gate (clean run said "affected by 0 vulnerabilities ... 2 in modules you require"). The count tracks the Go toolchain too: with a net/http import under go1.26.9 it reported 1 called stdlib vulnerability, so the metric can rise when the toolchain version changes; pin the toolchain (or the golang image tag) next to the baseline. Needs network to vuln.go.dev; offline it exits 1 and the metric exits non-zero (ratchet fails).
8. Coverage: `go test -coverprofile ./...` includes packages without tests (`cmd/app` counts at 0%), so the total drops when you add code without tests; that is the intended ratchet behaviour. Total printed with one decimal (`84.6`). Do not add `-coverpkg` unless you want cross-package coverage.
9. dupl counts each side of a duplicated pair as one issue (one pair prints 2). gocyclo `-over 10` flags functions with complexity above 10 (planted function: 13); the docs/03 threshold "complexity <= 10" matches.
10. go-licenses: your own module has no LICENSE file; pass `--ignore <your module path>` or it fails with "Not allowed license found for library <your module>". Version v1.6.0 ran fine on go1.26.9; A disallowed-licence metric was not tested against a planted problem, only the gate (exit 1 with `--allowed_licenses=MIT`).
11. Metric commands are POSIX shell (pipes, `$(...)`, `/tmp`). `check.py` and `ratchet.py` run them in a POSIX `sh` on every OS (`scripts/gate_shell.py`: `/bin/sh`, or Git for Windows `sh.exe` on Windows). The commands avoid GNU-only flags, so they also work with the BSD tools on macOS (not run on a Mac). Two metrics (`go vet ... | grep -c`, `staticcheck ... | wc -l`) can print a false 0 if the packages fail to load; run them after the build gate, or use the golangci-lint-based metrics, which are guarded.
12. `go build -trimpath -ldflags='-s -w'` gave identical sizes on two runs (1764 KB), so tolerance 0 worked; a different Go version or dependency bump changes it, so re-freeze the baseline in the same commit (the vulnerable x/text build was 1760 KB, i.e. a "better" size).

## Docker invocation pattern (Windows Git Bash, cache volume)

Build the tools image once (pinned versions):

```dockerfile
FROM golang:1.26
ENV GOBIN=/usr/local/bin GOFLAGS=-buildvcs=false
RUN go install github.com/fzipp/gocyclo/cmd/gocyclo@v0.6.0 \
 && go install github.com/golangci/golangci-lint/v2/cmd/golangci-lint@v2.15.0 \
 && go install golang.org/x/vuln/cmd/govulncheck@v1.10.0 \
 && go install golang.org/x/tools/cmd/goimports@v0.53.0 \
 && go install honnef.co/go/tools/cmd/staticcheck@v0.8.2 \
 && go install github.com/google/go-licenses@v1.6.0
```

```bash
docker build -t go-gates:1 .
docker volume create gocache
export MSYS_NO_PATHCONV=1   # Git Bash: stop path rewriting
docker run --rm -v "$(pwd -W):/work" -v gocache:/go -w /work -e GOFLAGS=-buildvcs=false go-gates:1 sh -c 'go vet ./... && golangci-lint run ./...'
```

`-v gocache:/go` caches the module download cache (`/go/pkg/mod`) and the build cache (`/root/.cache/go-build` is not in that volume; add `-v gocachebuild:/root/.cache/go-build` for a warmer build cache; not measured). `GOFLAGS=-buildvcs=false` avoids git "dubious ownership" errors for the mounted checkout. Prefer the pinned tools image over `golangci/golangci-lint` plus separate installs because all gates then run from one image. The official `golangci/golangci-lint` image was not tried.
