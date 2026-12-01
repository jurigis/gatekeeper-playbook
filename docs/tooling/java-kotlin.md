# Tooling: Java / Kotlin (Gradle with Kotlin DSL; Maven for Java) [new]

Part of the [tooling by stack](../08-tooling-by-stack.md) mapping. Read its "Rules for every stack" first. Status values: *verified in Docker* = run against a sample project with planted problems (gate non-zero on the problem, zero on the clean tree; metric a single number; wired through `scripts/check.py` and `scripts/ratchet.py`); *not executed* = written from tool documentation, check before relying on it.

Sections 1 to 4: Gradle. Section 5: Maven **[new]** (Java only, verified in a real project with planted problems on a dirty tree and twice in a row).

Verified in Docker with a sample project (mixed Kotlin + Java source sets, JUnit 5) with planted problems. Image `gradle:8.14-jdk21`
(Gradle 8.14.8, Temurin JDK 21.0.13.1, Kotlin plugin 2.0.21). `gradle` below means `./gradlew` in a real project.
Gradle is not a dependency of check.py/ratchet.py: the commands run from the project root.

## 1. Table

| Gate | Tool (pinned) | Gate command | Metric command (prints ONE number) | Status |
| --- | --- | --- | --- | --- |
| Format | Spotless 7.0.2 with ktlint 1.5.0 (Kotlin, `.kts`) and google-java-format 1.25.2 (Java) | `gradle spotlessCheck` | `format_files`: count of files with violations, parsed from the `spotlessCheck` output (needs only grep) | verified in Docker, JDK 21 / Gradle 8.14.8. Planted: exit 1 (3 files in the ratchet run); clean: exit 0, metric 0. It is a file count, not a violation count |
| Lint / static analysis | detekt 1.23.8 (Kotlin) + Checkstyle 10.21.1 + PMD 7.9.0 (Java) | `gradle detekt checkstyleMain checkstyleTest pmdMain` | `lint_issues`: `-PnoFail` makes the tasks write the XML reports without failing, then count `<error ` (detekt, Checkstyle) and `<violation ` (PMD) with grep | verified in Docker. Planted: all three tools exit 1; metric 10 for the planted pair, 0 clean. Without the `&&` guard a broken build would give a false 0 |
| Compile / types | kotlinc 2.0.21 + javac 21 (`-Xlint:all`), warnings as errors | `gradle compileKotlin compileJava compileTestKotlin compileTestJava` | `compiler_warnings`: `clean compile` with `-PnoWerror`, count lines starting `w: ` (Kotlin) or containing `: warning:` (javac) | verified in Docker. Planted deprecated call + raw type: gate exit 1; metric 3, clean 0 |
| Tests | JUnit Jupiter 5.11.4 (Kotlin and Java tests, one task) | `gradle test` | see Coverage | verified in Docker. Planted failing test: exit 1 |
| Coverage | JaCoCo (Gradle bundled) | `gradle test jacocoTestCoverageVerification` (rule: LINE >= 60 %) | `line_coverage_pct` (better = higher): last `<counter type="LINE">` of `jacocoTestReport.xml`, computed with sed + awk | verified in Docker. Clean 66.7. Planted uncovered code lowered it (44 % in the gate run, 4.9 in the ratchet run) and the coverage rule failed as intended |
| Architecture: import boundaries | ArchUnit 1.4.0 as JUnit 5 test, own Gradle task `archTest` | `gradle archTest` | none (a rule either holds or not; count violations only if you need a number, see gotcha) | verified in Docker. Planted `core -> shell` import: exit 1. Clean: exit 0 |
| Architecture: cycles | ArchUnit `slices().matching("com.example.(*)..").should().beFreeOfCycles()` | `gradle archTest` (same task) | none (see above) | verified in Docker. Planted slicea <-> sliceb cycle: exit 1 |
| Complexity | detekt `CyclomaticComplexMethod` (threshold 10) + PMD `CyclomaticComplexity` (methodReportLevel 10) | covered by the lint gate (same tasks) | `complexity_hotspots`: count of `CyclomaticComplex` in `detekt.xml` + PMD `main.xml` | verified in Docker. Planted 13-branch Kotlin and Java methods: metric 2 (1 detekt + 1 PMD), clean 0 |
| Duplicates | jscpd 4.0.5 (`npx`, Node 24 image) on `src`; detekt has no duplicate-code rule, Gradle PMD plugin does not run CPD | `npx --yes jscpd@4.0.5 src --min-lines 8 --min-tokens 60 --threshold 0 --silent` | `duplicate_blocks`: `statistics.total.clones` from the jscpd JSON report, read with `node -p` | verified in Docker (jscpd). Planted 17-line duplicate in two Java files: gate exit 1, metric 1; clean 0. PMD CPD standalone: not executed |
| Dependency audit | osv-scanner v2.2.2 on `gradle.lockfile` (Docker image, needs network to api.osv.dev). Alternative: Trivy 0.58.2 `fs` on the lockfile | `docker run --rm -v "$PWD:/work" -w /work ghcr.io/google/osv-scanner:v2.2.2 scan source -L gradle.lockfile` (exit 1 on findings) | `known_vulns`: count of `osv.dev/` rows in the scanner table; exit codes above 1 (network) are treated as errors | verified in Docker. log4j-core 2.14.1: exit 1, 9 findings; clean lockfile: exit 0, 0. Trivy gate (`aquasec/trivy:0.58.2 fs --scanners vuln --exit-code 1 --severity HIGH,CRITICAL gradle.lockfile`) also verified: exit 1 on log4j, 0 clean |
| Dependency audit (OWASP) | OWASP dependency-check Gradle plugin 12.1.0 | `gradle dependencyCheckAnalyze` | - | not executed: without an NVD API key the NVD database download did not finish within 12 minutes (killed after the timeout, no report produced). Needs `nvd.apiKey` and a persistent data dir |
| Build / artifact size | Gradle `jar` | `gradle jar && test "$(cat build/libs/*.jar \| wc -c)" -le 51200` (budget 50 KB) | `jar_kb`: jar bytes rounded up to KB | verified in Docker. Clean jar: 4 KB; with planted files 10 KB. Use `"tolerance": 1` |
| Licence check | none tried | - | - | not executed: out of timebox (candidate: Gradle plugin `com.github.jk1.dependency-license-report`) |
| Maven equivalents | see [section 5](#5-maven-java-new) | - | - | **[new]** verified in Docker for Java (planted problems, also with a dirty build directory and twice in a row); Kotlin on Maven not executed |

Verified with `check.py` and `ratchet.py` (templates copied, commands wrapped in `docker run`, see section 4):
- `check.py` clean: all 8 steps passed (exit 0). With each planted problem the matching step failed:
  fmt -> format; lint -> lint; warning -> types; failing test -> test; core->shell -> arch; cycle -> arch;
  complexity -> lint; duplicate -> dup; log4j lockfile -> audit. Other steps may also fail because planted code is
  also unformatted or uncovered (e.g. the coverage rule), which is expected.
- `ratchet.py`: `init` froze 8 metrics; `check` on clean printed `ok` for all (exit 0); with all problems planted `check`
  exited 1 with 8 x `WORSE`, and `tighten` refused; with a loosened baseline `check` printed `better` and `tighten`
  lowered it. A failing measurement (here: `gradle jar` failing on `-Werror`) exits 2, never counted as 0.

## 2. check.py and ratchet.py blocks (native commands)

`STEPS` (order: cheap first). Replace `gradle` by `./gradlew` if you use the wrapper.

```python
STEPS = [
    {"name": "format", "command": "gradle spotlessCheck", "quick": True},
    {"name": "lint",   "command": "gradle detekt checkstyleMain checkstyleTest pmdMain", "quick": True},
    {"name": "types",  "command": "gradle compileKotlin compileJava compileTestKotlin compileTestJava", "quick": True},
    {"name": "arch",   "command": "gradle archTest", "quick": True},
    {"name": "test",   "command": "gradle test jacocoTestCoverageVerification", "quick": True},
    {"name": "size",   "command": 'gradle jar && test "$(cat build/libs/*.jar | wc -c)" -le 51200'},
    {"name": "dup",    "command": "npx --yes jscpd@4.0.5 src --min-lines 8 --min-tokens 60 --threshold 0 --silent"},
    {"name": "audit",  "command": 'docker run --rm -v "$PWD:/work" -w /work ghcr.io/google/osv-scanner:v2.2.2 scan source -L gradle.lockfile'},
]
```

`METRICS` (all verified; each prints one number on its last line). Needs on the host: Gradle (JDK 21), Node for jscpd,
Docker for osv-scanner, and grep/sed/awk.

```python
METRICS = [
    {"name": "format_files",
     "command": r"gradle spotlessCheck --continue 2>&1 | grep -cE '^ {6}[^ ].*\.(kt|kts|java)$'"},
    {"name": "lint_issues",
     "command": r"gradle detekt checkstyleMain pmdMain -PnoFail -PnoWerror >/dev/null 2>&1 && cat build/reports/detekt/detekt.xml build/reports/checkstyle/main.xml build/reports/pmd/main.xml | grep -cE '<error |<violation '"},
    {"name": "complexity_hotspots",
     "command": r"gradle detekt pmdMain -PnoFail -PnoWerror >/dev/null 2>&1 && cat build/reports/detekt/detekt.xml build/reports/pmd/main.xml | grep -c 'CyclomaticComplex'"},
    {"name": "compiler_warnings",
     "command": r"""out=$(gradle clean compileKotlin compileJava -PnoWerror 2>&1) && echo "$out" | grep -cE '^w: |: warning:'"""},
    {"name": "duplicate_blocks",
     "command": r"""rm -rf build/jscpd && npx --yes jscpd@4.0.5 src --min-lines 8 --min-tokens 60 --reporters json --output build/jscpd --silent >/dev/null 2>&1 && node -p "require('./build/jscpd/jscpd-report.json').statistics.total.clones" """},
    {"name": "line_coverage_pct", "better": "higher",
     "command": r"""gradle test jacocoTestReport -PnoWerror >/dev/null 2>&1; grep -o '<counter type="LINE"[^>]*>' build/reports/jacoco/test/jacocoTestReport.xml | tail -1 | sed -E 's/.*missed="([0-9]+)" covered="([0-9]+)".*/\1 \2/' | awk '{printf "%.1f\n", 100*$2/($1+$2)}'"""},
    {"name": "jar_kb", "tolerance": 1,
     "command": r"""gradle jar -PnoWerror >/dev/null 2>&1 && cat build/libs/*.jar | wc -c | awk '{printf "%d\n", ($1+1023)/1024}'"""},
    {"name": "known_vulns",
     "command": r"""out=$(docker run --rm -v "$PWD:/work" -w /work ghcr.io/google/osv-scanner:v2.2.2 scan source -L gradle.lockfile 2>&1); [ $? -le 1 ] && echo "$out" | grep -c 'osv.dev/'"""},
]
```

Notes on these commands: `grep -c` exits 1 when the count is 0; ratchet.py only needs the printed `0`, so that is fine.
`line_coverage_pct` uses `;` so a failing test still yields a number from the fresh report; if compilation is broken the
stale report is used, so run the compile gate first (check.py order does). The commands are POSIX sh; `check.py` and `ratchet.py` run them in a POSIX `sh` on every OS (`scripts/gate_shell.py`). In the Gradle verification they ran inside Linux containers, started via `bash` wrapper scripts from Windows Python; the Windows `sh.exe` path was tested separately with synthetic commands only.

## 3. Gotchas and snippets

`build.gradle.kts` (the parts that matter; whole file verified):

```kotlin
plugins {
    kotlin("jvm") version "2.0.21"
    java
    jacoco
    checkstyle
    pmd
    id("io.gitlab.arturbosch.detekt") version "1.23.8"
    id("com.diffplug.spotless") version "7.0.2"
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")   // recommended for Gradle 8.x (not tested without it)
    testImplementation("com.tngtech.archunit:archunit-junit5:1.4.0")
}

// warnings as errors; -PnoWerror switches it off for measuring warning counts
val werror = !project.hasProperty("noWerror")
kotlin { compilerOptions { allWarningsAsErrors = werror } }
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(listOf("-Xlint:all", "-Xlint:-processing"))
    if (werror) options.compilerArgs.add("-Werror")
}

// unit tests without architecture tests; architecture tests as their own gate
tasks.test {
    useJUnitPlatform()
    filter { excludeTestsMatching("com.example.arch.*") }
    finalizedBy(tasks.jacocoTestReport)
}
tasks.register<Test>("archTest") {
    group = "verification"
    testClassesDirs = sourceSets.test.get().output.classesDirs
    classpath = sourceSets.test.get().runtimeClasspath
    useJUnitPlatform()
    filter { includeTestsMatching("com.example.arch.*") }
}

tasks.jacocoTestReport { reports { xml.required = true; html.required = false } }
tasks.jacocoTestCoverageVerification {
    violationRules { rule { limit { counter = "LINE"; minimum = "0.60".toBigDecimal() } } }
}

checkstyle { toolVersion = "10.21.1"; configFile = file("config/checkstyle/checkstyle.xml"); maxWarnings = 0 }
pmd { toolVersion = "7.9.0"; ruleSetFiles = files("config/pmd/ruleset.xml"); ruleSets = emptyList(); isConsoleOutput = true }
detekt {
    toolVersion = "1.23.8"
    config.setFrom("config/detekt/detekt.yml")      // contains: complexity: CyclomaticComplexMethod: {active: true, threshold: 10}
    buildUponDefaultConfig = true
    ignoreFailures = project.hasProperty("noFail")  // -PnoFail: write reports, do not fail (for metrics)
}
tasks.withType<io.gitlab.arturbosch.detekt.Detekt>().configureEach {
    reports { xml.required = true; html.required = false; sarif.required = true }
}
tasks.withType<Checkstyle>().configureEach { if (project.hasProperty("noFail")) ignoreFailures = true }
tasks.withType<Pmd>().configureEach { if (project.hasProperty("noFail")) ignoreFailures = true }

spotless {
    kotlin { target("src/**/*.kt"); ktlint("1.5.0") }
    java { target("src/**/*.java"); googleJavaFormat("1.25.2") }
    kotlinGradle { ktlint("1.5.0") }                // formats build.gradle.kts too: it failed the gate once during the test
}

// lock ONLY what ships. lockAllConfigurations() also locks pmd/checkstyle/detekt tool classpaths and made the
// "clean" audit report 10 findings in build tools (guava, commons-beanutils, pmd-core, ...).
configurations.matching { it.name == "runtimeClasspath" }.configureEach {
    resolutionStrategy.activateDependencyLocking()
}
// create / refresh the lockfile: gradle dependencies --write-locks --configuration runtimeClasspath
```

`config/checkstyle/checkstyle.xml` (minimal; extend as you like): `Checker > TreeWalker` with `UnusedImports`, `EmptyCatchBlock`,
`NeedBraces`, `EmptyStatement`. `config/pmd/ruleset.xml`: rules `bestpractices.xml/UnusedLocalVariable`,
`bestpractices.xml/UnusedPrivateMethod`, `errorprone.xml/EmptyCatchBlock`, `design.xml/CyclomaticComplexity` with
property `methodReportLevel=10`. Gradle's PMD plugin adds its default rule set unless `ruleSets = emptyList()` is set (documented behaviour; not tested here).

ArchUnit test (`src/test/java/com/example/arch/ArchitectureTest.java`, verified: both rules fail on the planted violations):

```java
@AnalyzeClasses(packages = "com.example", importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureTest {

  @ArchTest
  static final ArchRule coreDoesNotDependOnShell =
      noClasses().that().resideInAPackage("..core..")
          .should().dependOnClassesThat().resideInAPackage("..shell..");

  @ArchTest
  static final ArchRule noCyclesBetweenSlices =
      slices().matching("com.example.(*)..").should().beFreeOfCycles();
}
// imports: static ...lang.syntax.ArchRuleDefinition.noClasses, static ...library.dependencies.SlicesRuleDefinition.slices,
//          com.tngtech.archunit.core.importer.ImportOption, ...junit.AnalyzeClasses, ...junit.ArchTest, ...lang.ArchRule
```

Gotchas seen while verifying:
- ArchUnit sees Kotlin and Java classes alike (it reads bytecode); the cycle rule over `com.example.(*)..` also reports the
  planted `core -> shell` import as a cycle when `shell` already uses `core`, so one planted dependency can fail both rules.
- Planted code that is not covered by tests also trips the 60 % coverage rule; gate failures in `test` after adding code are not always test failures. Read the message.
- detekt's unused-variable finding is not a kotlinc warning with Kotlin 2.0 (K2); use a deprecated call to produce a compiler warning. Kotlin warnings do not show with `gradle -q`; do not use `-q` when counting `w: ` lines.
- Kotlin warnings-as-errors makes `compileKotlin` fail before any other task; keep the compile gate before lint in STEPS and
  pass `-PnoWerror` in metric commands, otherwise every metric fails (exit 2) as soon as one warning exists (this happened to `jar_kb`
  until `-PnoWerror` was added).
- Two Gradle containers sharing one cache volume lock each other ("Timeout waiting to lock journal cache"). Run Gradle containers one at a time per cache volume.
- Spotless reports file paths, not violation counts; a file count is the cheap metric. `spotlessApply` fixes all.
- OWASP dependency-check without an NVD API key is not usable in a time-boxed gate; keep it for a nightly job with a key and a cached data dir. The osv-scanner / Trivy path scans the lockfile only (direct and transitive runtime dependencies), needs network, and finds advisories OWASP would not label identically.
- Trivy runs offline once its DB is cached (`-v trivy-cache:/root/.cache`); osv-scanner needs network (exit 127 on network errors, hence the `[ $? -le 1 ]` guard).
- `jscpd` thresholds: with `--min-lines 8 --min-tokens 60` the planted 17-line block was found as 1 clone; tune per project. Only the Java duplicate was exercised; Kotlin duplicates were not tested.
- Gradle prints "Daemon will be stopped at the end of the build" noise when `org.gradle.daemon=false` (set in `gradle.properties` to keep container runs clean); it does not affect exit codes.

Maven: see section 5.

## 4. Docker invocation pattern

```bash
# Gradle (JDK 21), cache in a named volume. Git Bash on Windows: MSYS_NO_PATHCONV=1 and $(pwd -W) instead of $PWD.
MSYS_NO_PATHCONV=1 docker run --rm \
  -v "$(pwd -W):/work" -v gradle-cache:/home/gradle/.gradle -w /work \
  gradle:8.14-jdk21 gradle --console=plain spotlessCheck

# Node tools (jscpd)
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/work" -v npm-cache:/root/.npm -w /work node:24 \
  npx --yes jscpd@4.0.5 src --min-lines 8 --min-tokens 60 --threshold 0 --silent

# Dependency audit (needs network)
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/work" -w /work ghcr.io/google/osv-scanner:v2.2.2 scan source -L gradle.lockfile
```

First run downloads the Gradle distribution and all plugins (about 1 minute); with the cache volume a full gate run took
about 1.5 to 2 minutes in this sample project, a single gradle step 7 to 20 seconds. The gradle image runs as user `gradle`; files written to the bind mount (build/, reports) were readable from Windows.

## 5. Maven (Java) [new]

Verified in Docker in a real project (early milestone, one Maven module, Java 21, small code base), not in a sample project.
Image `maven:3.9.16-eclipse-temurin-21@sha256:99e61abcff91a9b1333463bd8451fb18495d6eba9250ac66a338b518f8278320`
(Maven 3.9.16, Temurin JDK 21.0.12.1). Host: Windows 11, Git Bash `sh.exe`, Docker Desktop with Linux containers. The pom
used `spring-boot-starter-parent` 4.1.3 as parent: it pins maven-compiler-plugin 3.15.0, Surefire and Failsafe 3.5.6,
maven-enforcer-plugin 3.6.3, cyclonedx-maven-plugin 2.9.3 and JUnit 6.0.3, and binds the CycloneDX SBOM goal. Without that
parent, pin these versions in `pluginManagement` and bind the SBOM goal yourself (not executed).

Status *verified in Docker (planted problems, also with a dirty build directory and twice in a row)* means: one copy of the
project per planted problem, **including the build directories of a previous full gate run**, then
`python scripts/check.py --only <gate> --out-dir <same dir>` **twice**. Every planted problem was red in both runs; the clean
copy was green in both runs (format, types, lint, arch, test, dup, audit; a single gate took 3 to 10 seconds with a warm
cache). Why the dirty tree matters: [08, rule 9](../08-tooling-by-stack.md#rules-for-every-stack).

### 5.1 Table

| Gate | Tool (pinned) | Gate command (all `mvn` calls go through `scripts/maven.sh`, 5.7) | Planted problems (red in both runs) | Status |
| --- | --- | --- | --- | --- |
| Format | spotless-maven-plugin 3.12.0 with google-java-format 2.0.0 | `mvn spotless:check` | badly formatted class | verified in Docker (planted problems, also with a dirty build directory and twice in a row) |
| Compile / types + build rules | maven-compiler-plugin 3.15.0 (javac 21, `-Xlint:all -Xlint:-processing`, `failOnWarning`) + maven-enforcer-plugin 3.6.3 in phase `validate` | `mvn test-compile` | deprecated call (`new Integer(5)`); raw type; the same warning after the lint gate had compiled it without `-Werror`; a dependency with a version range (enforcer `banDynamicVersions`, red in every lifecycle gate) | verified in Docker (same) |
| Lint | maven-checkstyle-plugin 3.6.0 + Checkstyle 14.4.0; maven-pmd-plugin 3.28.0 + PMD 7.29.0 | `mvn test-compile checkstyle:check pmd:check -Dapp.werror=false` (PMD needs compiled classes) | unused import; empty catch block; unused private method + unused local; cyclomatic complexity 11 (complexity 10 stays green) | verified in Docker (same) |
| Architecture: boundaries and cycles | ArchUnit 1.5.1 (`archunit-junit5`), run by Surefire as its own gate | `mvn test -Djacoco.skip=true -Dtest='com.example.arch.*Test' -Dapp.werror=false` | core -> adapter; application -> framework class; adapter -> other adapter; cycle between two top-level packages; cycle between two nested packages; I/O class in core; class outside every layer; `allowEmptyShould` removed from a rule over an empty package | verified in Docker (same) |
| Tests + coverage | Surefire 3.5.6 (`failIfNoTests`), JaCoCo 0.8.16 (LINE >= 60 %, `append=false`), enforcer `requireFilesExist` on the execution data | `mvn test -Dapp.werror=false` | failing assertion; uncovered class (ratio 0.22); the only test deleted while old test reports and `jacoco.exec` were still in the build directory; a custom Surefire `argLine` that drops the JaCoCo agent | verified in Docker (same) |
| Integration tests | maven-failsafe-plugin 3.5.6 (`*IT.java`) | `mvn verify -DskipUTs=true -Dapp.werror=false` | - | not executed (configured, no integration test existed yet) |
| Build / artifact size | `mvn package` + size budget | `mvn package -DskipUTs=true -Dapp.werror=false` + budget check | - | not executed |
| Duplicates | jscpd 4.0.5 from a committed `package-lock.json` in `node:24.22.3` (5.6) | `sh scripts/dup.sh` | duplicated method in two classes; only files shorter than 7 lines left (0 files analysed) | verified in Docker (same) |
| Dependency audit | cyclonedx-maven-plugin 2.9.3 (SBOM, runtime scopes) + osv-scanner v2.2.2 (5.5) | `sh scripts/audit.sh` (needs network) | log4j-core 2.14.1; an `osv-scanner.toml` planted under `src/` | verified in Docker (same). Clean SBOM: 21 packages, 0 findings |
| Secret scan | gitleaks 8.30.1 through a wrapper script | `python scripts/secret_scan.py` | - | wrapper behaviour observed while building it (see [secret scan](secret-scan.md)); not part of the dirty-tree fixture run |
| Ratchet metrics | - | - | - | not executed: no baseline yet. The Gradle `METRICS` commands need other report paths on Maven (Checkstyle, PMD and JaCoCo XML under the build directory) |
| Kotlin on Maven | - | - | - | not executed |

### 5.2 check.py block

`STEPS` (the copied `check.py` template plus one change: it exports `GATE_PYTHON=sys.executable`, so the shell scripts start
the Docker helper with the same Python).

```python
def _mvn(gate, args):
    # every Maven gate builds in its own, freshly deleted directory $GATE_OUT_DIR/maven/<gate> (scripts/maven.sh)
    return f"GATE_BUILD={gate} sh scripts/maven.sh {args}"

_NO_WERROR = "-Dapp.werror=false"   # only "types" keeps javac warnings as errors: one warning fails exactly one gate
STEPS = [
    {"name": "format",  "command": _mvn("format", "spotless:check"), "quick": True},
    # phase validate (enforcer rules) + javac with -Werror
    {"name": "types",   "command": _mvn("types", "test-compile"), "quick": True},
    {"name": "lint",    "command": _mvn("lint", "test-compile checkstyle:check pmd:check " + _NO_WERROR), "quick": True},
    # ArchUnit only: Surefire excludes the arch package in the normal run, -Dtest overrides the excludes
    {"name": "arch",    "command": _mvn("arch", "test -Djacoco.skip=true -Dtest='com.example.arch.*Test' " + _NO_WERROR), "quick": True},
    # unit tests (0 tests = red) + JaCoCo report + LINE check + "execution data exists", all in phase test
    {"name": "test",    "command": _mvn("test", "test " + _NO_WERROR), "quick": True},
    {"name": "itest",   "command": _mvn("itest", "verify -DskipUTs=true " + _NO_WERROR),
     "skip": "no *IT.java yet"},
    {"name": "size",    "command": _mvn("size", "package -DskipUTs=true " + _NO_WERROR),
     "skip": "budget is set after the first build"},
    {"name": "dup",     "command": "sh scripts/dup.sh"},
    {"name": "secrets", "command": "python scripts/secret_scan.py"},
    {"name": "audit",   "command": "sh scripts/audit.sh"},
]
```

### 5.3 pom.xml (the parts that matter)

Switches, all defaulting to the strict setting:

```xml
<properties>
  <java.version>21</java.version>
  <app.buildDir>${project.basedir}/target</app.buildDir>   <!-- -Dapp.buildDir=DIR: maven.sh gives every gate its own -->
  <app.werror>true</app.werror>                            <!-- -Dapp.werror=false: warnings are not errors -->
  <skipTests>false</skipTests>
  <skipUTs>${skipTests}</skipUTs>                          <!-- -DskipUTs=true: no unit tests (itest, size) -->
  <jacoco.skip>${skipUTs}</jacoco.skip>                    <!-- no tests, no coverage; -Djacoco.skip=true for arch -->
  <app.coverage.line.minimum>0.60</app.coverage.line.minimum>
</properties>

<build>
  <directory>${app.buildDir}</directory>
  <pluginManagement><plugins>
    <!-- not used; pinned only because requirePluginVersions also checks the site lifecycle -->
    <plugin><groupId>org.apache.maven.plugins</groupId><artifactId>maven-site-plugin</artifactId><version>3.22.0</version></plugin>
  </plugins></pluginManagement>
```

Compiler, Surefire, JaCoCo, Enforcer:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <configuration>
    <showWarnings>true</showWarnings>
    <failOnWarning>${app.werror}</failOnWarning>
    <compilerArgs combine.children="append"><arg>-Xlint:all</arg><arg>-Xlint:-processing</arg></compilerArgs>
  </configuration>
</plugin>

<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <skipTests>${skipUTs}</skipTests>
    <failIfNoTests>true</failIfNoTests>                     <!-- a run without tests is red -->
    <excludes><exclude>com/example/arch/**</exclude></excludes>   <!-- architecture tests run in their own gate -->
  </configuration>
</plugin>

<plugin>
  <groupId>org.jacoco</groupId>
  <artifactId>jacoco-maven-plugin</artifactId>
  <version>0.8.16</version>
  <executions>
    <execution><id>prepare-agent</id><goals><goal>prepare-agent</goal></goals>
      <configuration><append>false</append></configuration></execution>     <!-- fresh data, never merged with old runs -->
    <execution><id>report</id><phase>test</phase><goals><goal>report</goal></goals>
      <configuration><formats><format>XML</format></formats></configuration></execution>
    <execution><id>check</id><phase>test</phase><goals><goal>check</goal></goals>
      <configuration><rules><rule><element>BUNDLE</element><limits><limit>
        <counter>LINE</counter><value>COVEREDRATIO</value><minimum>${app.coverage.line.minimum}</minimum>
      </limit></limits></rule></rules></configuration></execution>
  </executions>
</plugin>

<!-- declared AFTER jacoco-maven-plugin: executions bound to the same phase run in declaration order -->
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-enforcer-plugin</artifactId>
  <executions>
    <execution><id>enforce</id><phase>validate</phase><goals><goal>enforce</goal></goals>
      <configuration><rules>
        <requireMavenVersion><version>[3.9.16,4)</version></requireMavenVersion>
        <requireJavaVersion><version>[21,22)</version></requireJavaVersion>
        <banDynamicVersions/>          <!-- no version ranges, no LATEST/RELEASE -->
        <dependencyConvergence/>       <!-- one version per transitive dependency -->
        <requirePluginVersions/>       <!-- every plugin pinned -->
      </rules></configuration></execution>
    <!-- "no execution data = fail": jacoco:check skips silently without jacoco.exec -->
    <execution><id>coverage-data</id><phase>test</phase><goals><goal>enforce</goal></goals>
      <configuration>
        <skip>${jacoco.skip}</skip>
        <rules><requireFilesExist>
          <message>No JaCoCo execution data or report: the coverage check did not run</message>
          <files>
            <file>${project.build.directory}/jacoco.exec</file>
            <file>${project.reporting.outputDirectory}/jacoco/jacoco.xml</file>
          </files>
        </requireFilesExist></rules>
      </configuration></execution>
  </executions>
</plugin>
```

Checkstyle and PMD: plugin plus the tool version as a plugin dependency (Checkstyle: `com.puppycrawl.tools:checkstyle`;
PMD: `pmd-core`, `pmd-java`, `pmd-javascript`, `pmd-jsp`, all at the same version, because the plugin pulls in all four).
Checkstyle: `includeTestSourceDirectory=true`, `failOnViolation=true`, `violationSeverity=warning`,
`maxAllowedViolations=0`. PMD: only the project rule set (`<rulesets><ruleset>config/pmd/ruleset.xml</ruleset></rulesets>`),
`includeTests=true`, `failOnViolation=true`, `failurePriority=5`, `printFailingErrors=true`, `linkXRef=false`,
`targetJdk=${java.version}`. Rule files as in section 3, plus Checkstyle `FileLength` (max 400) and `MethodLength` (max 60),
and PMD `CyclomaticComplexity` with `methodReportLevel=11` (see gotchas).

### 5.4 ArchUnit as its own gate

ArchUnit runs as a JUnit test, excluded from the unit-test run (Surefire `excludes`) and selected in the `arch` gate with
`-Dtest=...`. `ImportOption.DoNotIncludeTests` only recognises the default locations (`target/test-classes` and the Gradle
and IDE equivalents). With the build directory moved per gate it no longer matches, so the compiled tests would be imported
as production classes. Custom option (verified):

```java
@AnalyzeClasses(packages = "com.example", importOptions = ArchitectureTest.ExcludeTestClasses.class)
class ArchitectureTest {

  /** DoNotIncludeTests only knows target/test-classes; the gates build elsewhere, so match the Maven folder name. */
  static final class ExcludeTestClasses implements ImportOption {
    @Override
    public boolean includes(Location location) {
      return !location.contains("/test-classes/");
    }
  }

  @ArchTest
  static final ArchRule everyClassResidesInALayer =
      classes().should().resideInAnyPackage("com.example.core..", "com.example.application..",
          "com.example.adapters..", "com.example.bootstrap..");

  @ArchTest
  static final ArchRule coreDependsOnlyOnJava =
      classes().that().resideInAPackage("com.example.core..")
          .should().onlyDependOnClassesThat().resideInAnyPackage("java..", "com.example.core..");

  /** Every package is its own slice, so cycles are found at any depth, also inside one layer. */
  @ArchTest
  static final ArchRule noCyclesBetweenPackages =
      slices().matching("com.example.(**)").should().beFreeOfCycles();
}
```

Further rules of the same shape were verified: application depends only on core and Java; no I/O classes
(`java.nio.file..`, `java.io.File*`, sockets, `java.net.http..`, `java.sql..`) in core and application; only bootstrap
depends on adapters; adapters do not depend on each other (`slices().matching("com.example.adapters.(*)..")
.should().notDependOnEachOther()`); nothing depends on bootstrap.

### 5.5 Dependency audit: CycloneDX SBOM + osv-scanner (fail closed)

There is no Maven lockfile, so the audit scans a fresh SBOM. `scripts/audit.sh`:

1. Fail if an `osv-scanner.toml` exists anywhere in the repository (outside `.git` and the gate output directory): it can
   ignore vulnerabilities.
2. `mvn generate-resources` in the gate's own build directory writes `<build dir>/classes/META-INF/sbom/application.cdx.json`
   (runtime scopes only; binding and path came from the Boot parent). Fail if it is missing.
3. Run osv-scanner with only the SBOM directory mounted read-only:
   `scan source -L /sbom/application.cdx.json`. Fail on any non-zero exit (1 = known vulnerabilities, 127/128 = scanner,
   network or "no packages" error).
4. Fail unless the log contains `found N packages` with N > 0: an SBOM that was not read must not look clean.

### 5.6 Duplicates: jscpd from a lockfile

- `tools/jscpd/package.json` with `"dependencies": {"jscpd": "4.0.5"}` plus the committed `package-lock.json` (all
  transitive packages pinned). Inside the node container: copy both to `/tmp`, `npm ci --ignore-scripts --no-audit --no-fund`
  (no install scripts run), then `./node_modules/.bin/jscpd /src --min-lines 8 --min-tokens 60 --threshold 0 --reporters console,json --output <dir>`.
- Mount only `src` and the tools directory, both read-only (not the repository root: no `.env`, no build output).
- Fail on a non-zero jscpd exit **and** when `statistics.total.sources` in the JSON report is 0 or missing. Print the list of
  analysed files.
- Files with fewer than 7 lines are not analysed (jscpd 4.0.5 counts the empty line after the final newline against
  `--min-lines 8`), e.g. `package-info.java`. The analysed count can be lower than the number of `.java` files.

### 5.7 Docker helper pattern

All gate containers (Maven, node, osv-scanner, gitleaks) start through one small Python helper (`scripts/docker_gate.py`,
standard library only), so pins, limits and the container user live in one place (condensed from the verified helper):

```python
IMAGES = {   # tag + multi-arch index digest
    "maven": "maven:3.9.16-eclipse-temurin-21@sha256:99e61abcff91a9b1333463bd8451fb18495d6eba9250ac66a338b518f8278320",
    "node": "node:24.22.3@sha256:9d266751ca3d7fdbe651c878ffd5ad0a42fed49a18c283509267c97f025b7496",
    "osv-scanner": "ghcr.io/google/osv-scanner:v2.2.2@sha256:fd62daecbaaed24442031574540e8af6dbaf0ab0a3e28c626bec0dd235a28346",
    "gitleaks": "zricethezav/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f",
}
LIMITS = {"maven": ("2", "3g"), "node": ("1", "1g"), "osv-scanner": ("1", "1g"), "gitleaks": ("1", "1g")}  # cpus, memory

def argv(image, mounts=(), mounts_ro=(), caches=(), env=(), workdir=None, command=()):
    cpus, memory = LIMITS[image]
    args = ["docker", "run", "--rm", "--cpus", cpus, "--memory", memory]
    if hasattr(os, "getuid") and os.name != "nt":              # Linux/macOS: files on the bind mount belong to the caller
        args += ["--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp"]
    args += [a for h, c in mounts for a in ("-v", f"{Path(h).resolve()}:{c}")]        # native absolute paths, no pwd -W
    args += [a for h, c in mounts_ro for a in ("-v", f"{Path(h).resolve()}:{c}:ro")]
    args += [a for n, c in caches for a in ("-v", f"{cache_source(n)}:{c}")]
    # cache_source: Windows -> named volume "<project>-<name>"; Linux/macOS -> host dir ~/.cache/<project>/<name>
    # (a fresh named volume belongs to root and is not writable with --user)
    ...
```

`scripts/maven.sh` (POSIX sh): checks that `GATE_OUT_DIR` is a relative path inside the repository and `GATE_BUILD` is a
plain name, sets the build directory to `$GATE_OUT_DIR/maven/$GATE_BUILD`, **deletes it**, then runs
`mvn --batch-mode --no-transfer-progress --strict-checksums -Duser.home=/var/maven -Dapp.buildDir=/work/<build dir> "$@"`
through the helper (repository mounted at `/work`, `~/.m2` cache mounted at `/var/maven/.m2`, `MAVEN_CONFIG=/var/maven/.m2`).
Without `GATE_OUT_DIR` it builds in `target/`. Shell callers still export `MSYS_NO_PATHCONV=1` so Git Bash does not rewrite
`/work`-style arguments.

The Windows branch (image user, named volumes) is verified. The **Linux and macOS branch (`--user`, host cache directory)
is not executed**.

**Cleanup [new]:** `$GATE_OUT_DIR/maven/` is per-run build output (about 300 MB per out dir in the real project);
every full run deletes and rebuilds it, so it is the heavy sub-directory for
[`clean_tmp.py`](../../templates/scripts/clean_tmp.py): `python scripts/clean_tmp.py --heavy maven` (dry run), then
`--apply`. The `~/.m2` cache volume is a dependency cache and never part of it. Only an `--only` run that reads
another gate's build output (e.g. `check.py --only ratchet`) still needs it: see
[08, Local gate output and caches](../08-tooling-by-stack.md#local-gate-output-and-caches-new).

### 5.8 Gotchas seen while verifying

- **Incremental builds gave false greens.** With one shared `target/`: the lint gate compiled a planted warning with
  `-Dapp.werror=false`; the `types` gate then found the classes up to date, compiled nothing and passed. After the only test
  was deleted, old test reports and `jacoco.exec` were still there and the `test` gate passed. A first fixture round on fresh
  copies had not shown either; a review found them. Fix: a freshly deleted build directory per gate (`-Dapp.buildDir`),
  `failIfNoTests`, JaCoCo `append=false` and the `requireFilesExist` rule. Since then every fixture also runs on a dirty tree
  and twice ([08, rule 9](../08-tooling-by-stack.md#rules-for-every-stack)).
- **A shared `target/` between parallel runs**: two agents running gates at the same time overwrite each other's classes and
  reports. The per-gate directory sits under `check.py --out-dir`, so different out dirs never share files.
- **`jacoco:check` skips silently without execution data.** A custom Surefire `<argLine>` replaces the `argLine` property
  that `prepare-agent` sets, so tests ran without the agent and the check skipped (planted: red only because of the
  `requireFilesExist` rule). JaCoCo documents `@{argLine} <your options>` for combining both (not executed).
- **PMD `methodReportLevel` is ">=":** level 10 already reports a method with complexity 10. For the guideline "complexity
  over 10" ([03](../03-engineering-standards.md) section 4) use 11 (planted: 10 green, 11 red). The Gradle setup in section 3
  uses 10, which is one stricter.
- PMD 7 with the Maven plugin prints a warning about adding `jrt-fs.jar` to the aux classpath; it does not affect the result
  (env var `PMD_JAVA_DISABLE_AUX_CLASSPATH_WARNINGS=true` hides it).
- `requirePluginVersions` also checks plugins of the site lifecycle: pin `maven-site-plugin` even if unused.
- Every gate that runs a lifecycle phase runs the enforcer in `validate`, so a planted version range fails `types` and `test`
  alike. Expected.
- ArchUnit fails a rule that checked no classes ("failed to check any classes"; `archRule.failOnEmptyShould` is on by
  default). `allowEmptyShould(true)` is for a layer that has no classes yet; remove it when the first class arrives. A package
  that only contains `package-info.java` is not empty (javac emits `package-info.class`), so the rule already has a class.
- Slices `com.example.(*)..` (Gradle example) treat everything below a top-level package as one slice and miss cycles inside
  it (by slice semantics; not planted with `(*)..`); `com.example.(**)` found the planted cycle between two nested packages.
- `-Dtest=...` overrides the Surefire `excludes`; with no match Surefire fails (documented default
  `failIfNoSpecifiedTests=true`; not planted separately).
- **gitleaks pitfalls** (all stacks, details in [secret scan](secret-scan.md)): `git` mode can scan 0 commits and still exit 0;
  `.gitleaks.toml` and `.gitleaksignore` are loaded automatically and can hide findings; an inline `gitleaks:allow` hides a
  line unless the gate passes `--ignore-gitleaks-allow`; `dir` mode does not honour `.gitignore`.

### 5.9 Not executed (Maven)

Kotlin on Maven; ratchet `METRICS` for Maven; the Failsafe integration-test gate and the size budget (configured, never
red/green tested); a pom without the Spring Boot parent (plugin versions and SBOM binding then need explicit configuration);
the Linux and macOS branch of the Docker helper; JaCoCo `@{argLine}`; OWASP dependency-check and a licence check for Maven;
a run inside CI.
