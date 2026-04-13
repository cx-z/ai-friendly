# AI-Friendliness Code Checker -- Methodology

---

## 1. Problem Statement

**"AI-friendly" code** is code that an AI coding assistant can reliably understand, navigate, and safely modify with minimal hallucination risk and maximal context efficiency.

AI assistants operate under constraints that humans do not share: limited context windows, no runtime introspection, reliance on textual signals (names, types, docs, file structure) rather than institutional knowledge or debugger access. Code that is clear to a human with 3 years of project experience may be opaque to an AI that sees only 200K tokens of context.

### AI-Friendly (good signals)

- Explicit type annotations on function signatures (Swift: return types, parameter types; no implicit `Any`)
- A `CLAUDE.md` / `AGENTS.md` at the module root explaining key classes, entry points, and conventions
- Small, single-responsibility files (under ~400 lines) with descriptive names
- The standard documentation quartet (`interface.md`, `workflow.md`, `domain.md`, `rule.md`) present
- Functions under ~50 lines with clear names that reveal intent
- Pinned dependency versions in podspec / Podfile
- Tests co-located or clearly mapped to source files
- AB test registrations with clear key names and documentation of variants

### Not AI-Friendly (risk signals)

- 2000+ line "god files" mixing unrelated concerns
- Functions with 10+ parameters and no doc comment
- ObjC/Swift hybrid in the same module without bridge documentation
- Magic numbers, string-keyed dictionaries with undocumented schemas
- No `CLAUDE.md` or `AGENTS.md` -- AI has no module-level orientation
- Circular dependencies between modules (AI cannot reason about build order)
- Hardcoded secrets, PII in string literals, credentials in source
- No tests -- AI cannot verify its own changes

---

## 2. Inputs

| Input | Type | Required | Description |
|-------|------|----------|-------------|
| `target_path` | String (folder path) | Yes | Root folder to analyze |
| `--languages` | `[String]` | No (auto-detect) | Languages to analyze: `swift`, `objc`, `python`, etc. |
| `--config` | String (file path) | No | Path to `.ai-friendly.yml` for custom weights/rules |
| `--baseline` | String (file path) | No | Previous report JSON for delta comparison |
| `--format` | Enum | No (default: `both`) | `human`, `json`, or `both` |
| `--output-dir` | String (folder path) | No | Directory for report files (prints to stdout if omitted) |
| `--ci` | Flag | No | CI mode: exit non-zero if critical findings exist or score is below threshold |
| `--threshold` | Float | No | Minimum passing score for CI mode |
| `--version` | Flag | No | Print version and exit |

Exclude patterns are configured via `.ai-friendly.yml` (see Section 8), not as CLI arguments.

---

## 3. Outputs

The tool produces two outputs:

1. **Human-readable report** -- Markdown summary with category scores, top issues, and prioritized suggestions
2. **Machine-readable report** -- JSON following a defined schema (see Section 7) for CI integration, trend tracking, and IDE overlays

---

## 4. High-Level Architecture

```mermaid
flowchart TD
    subgraph input [Input Layer]
        CLI["CLI / API Entry"]
        Config["Config Loader (.ai-friendly.yml)"]
    end

    subgraph discovery [Discovery Layer]
        LangDetect["Language Detector"]
        FileTree["File Tree Walker"]
        MetaScanner["Metadata Scanner (CLAUDE.md, README, podspec, tests)"]
    end

    subgraph analysis [Analysis Layer]
        StructAnalyzer["Structure Analyzer (file sizes, function lengths, nesting)"]
        TypeAnalyzer["Type Clarity Analyzer (signatures, return types, generics)"]
        DocAnalyzer["Documentation Analyzer (docstrings, CLAUDE.md, quartet)"]
        NamingAnalyzer["Naming Analyzer (consistency, descriptiveness)"]
        ComplexityAnalyzer["Complexity Analyzer (cyclomatic, cognitive)"]
        DepAnalyzer["Dependency Analyzer (podspec, imports, circularity)"]
        TestAnalyzer["Test Presence Analyzer"]
        SafetyAnalyzer["Safety Scanner (secrets, PII, hardcoded values)"]
        ABAnalyzer["AB Test Analyzer (multi-framework detection)"]
        CustomAnalyzer["Custom Check Analyzer (user-defined regex)"]
    end

    subgraph scoring [Scoring Layer]
        Aggregator["Score Aggregator (weighted categories)"]
        Comparator["Baseline Comparator (delta from previous)"]
    end

    subgraph output [Output Layer]
        JSONReport["JSON Report Generator"]
        MarkdownReport["Markdown Report Generator"]
        Suggestions["Suggestion Engine (prioritized fixes)"]
    end

    CLI --> Config
    CLI --> FileTree
    Config --> Aggregator
    FileTree --> LangDetect
    FileTree --> MetaScanner
    LangDetect --> StructAnalyzer
    LangDetect --> TypeAnalyzer
    LangDetect --> DocAnalyzer
    LangDetect --> NamingAnalyzer
    LangDetect --> ComplexityAnalyzer
    MetaScanner --> DocAnalyzer
    MetaScanner --> DepAnalyzer
    MetaScanner --> TestAnalyzer
    MetaScanner --> SafetyAnalyzer
    LangDetect --> ABAnalyzer
    LangDetect --> CustomAnalyzer
    StructAnalyzer --> Aggregator
    TypeAnalyzer --> Aggregator
    DocAnalyzer --> Aggregator
    NamingAnalyzer --> Aggregator
    ComplexityAnalyzer --> Aggregator
    DepAnalyzer --> Aggregator
    TestAnalyzer --> Aggregator
    SafetyAnalyzer --> Aggregator
    ABAnalyzer --> Aggregator
    CustomAnalyzer --> Aggregator
    Aggregator --> Comparator
    Comparator --> JSONReport
    Comparator --> MarkdownReport
    Aggregator --> Suggestions
    Suggestions --> MarkdownReport
    Suggestions --> JSONReport
```

### Component Responsibilities

- **Discovery Layer**: Walks the file tree, detects languages (by extension + shebang), identifies metadata files (CLAUDE.md, AGENTS.md, podspec, Package.swift, Makefile, README, test directories)
- **Analysis Layer**: Ten pluggable analyzers, each producing findings with category, severity, file location, and a machine-readable check ID. Analyzers are language-aware but share a common output interface. The AB Test Analyzer uses built-in heuristic patterns to detect experiment and feature flag usage across common frameworks; the Custom Check Analyzer runs user-defined regex patterns from `.ai-friendly.yml`.
- **Scoring Layer**: Aggregates per-check scores into category scores, then into an overall score. Compares against baseline for delta reporting.
- **Output Layer**: Formats findings into JSON and Markdown. The Suggestion Engine maps each finding to a concrete, actionable fix description.

---

## 5. Key Checks and Heuristics (Prioritized)

### Priority 1 -- Critical (highest impact on AI effectiveness)

| # | Check | What it detects | Expected output |
|---|-------|-----------------|-----------------|
| 1.1 | **CLAUDE.md / AGENTS.md presence** | Whether the module root has AI orientation docs | `pass` / `fail` + path suggestion |
| 1.2 | **File size** | Files exceeding 400 lines (warning) / 800 lines (critical) | Per-file line count + severity |
| 1.3 | **Function/method length** | Functions exceeding 50 lines (warning) / 100 lines (critical) | Per-function line count + location |
| 1.4 | **Type annotation completeness** | Swift functions missing return types, parameters typed as `Any`, ObjC methods missing nullability annotations | Percentage of fully-typed signatures |
| 1.5 | **Secrets / credentials** | Hardcoded API keys, tokens, passwords, private keys in source | `critical` finding with file:line |
| 1.6 | **PII in source** | Email addresses, SSN patterns in string literals | `warning` finding with file:line |

### Priority 2 -- High (strong correlation with AI success)

| # | Check | What it detects | Expected output |
|---|-------|-----------------|-----------------|
| 2.1 | **Documentation quartet** | Presence of `interface.md`, `workflow.md`, `domain.md`, `rule.md` under `docs/` | Checklist of present/missing |
| 2.2 | **Docstring coverage** | Percentage of public functions/types with doc comments (`///` in Swift, `/** */` in ObjC) | Coverage percentage per file |
| 2.3 | **Cyclomatic complexity** | Functions with complexity > 10 (warning) / > 20 (critical) | Per-function complexity score |
| 2.4 | **Naming descriptiveness** | Single-character variable names outside loops, abbreviated names under 3 chars, non-English identifiers | Count of flagged names per file |
| 2.5 | **Test presence** | Whether source files have corresponding test files; presence of test targets | Coverage map: source -> test |
| 2.6 | **Parameter count** | Functions with > 5 parameters (warning) / > 8 (critical) | Per-function parameter count |

### Priority 3 -- Medium (improve AI context quality)

| # | Check | What it detects | Expected output |
|---|-------|-----------------|-----------------|
| 3.1 | **Dependency pinning** | Podspec/Podfile dependencies without version pinning | List of unpinned deps |
| 3.2 | **Import clarity** | Wildcard imports in Swift (e.g., `import Module.*`). *Note: circular import detection and ObjC/Swift bridge doc checking are not yet implemented.* | Count of import issues |
| 3.3 | **Magic values** | Hardcoded numeric literals (outside 0, 1, -1) with context-aware filtering to reduce false positives. *Note: undocumented string constant detection is not yet implemented.* | Count + locations |
| 3.4 | **README presence** | Whether the module has a README.md | `pass` / `fail` |
| 3.5 | **AB test documentation** | AB test / feature flag usage detected via built-in heuristic patterns covering common frameworks (Firebase Remote Config, Optimizely, LaunchDarkly, generic `abTest`/`featureFlag`/`experiment` APIs, decorators); checks whether each usage site has a doc comment explaining variants and purpose. Projects can extend detection with `ab_test.extra_patterns`. | Documented / undocumented ratio; list of undocumented usage sites |
| 3.6 | **Nesting depth** | Code blocks nested > 4 levels deep | Per-function max nesting depth |

### Priority 4 -- Low (nice-to-have signals)

| # | Check | What it detects | Expected output |
|---|-------|-----------------|-----------------|
| 4.1 | **Consistent naming convention** | Mixed camelCase/snake_case within the same file | Convention violations |
| 4.2 | **Dead code indicators** | Commented-out code blocks > 5 lines | Locations of dead code |
| 4.3 | **Logging quality** | Print statements vs structured logging; log level usage. *Not yet implemented.* | Count of raw `print()` calls |
| 4.4 | **Error handling patterns** | Empty catch blocks, force-unwraps in Swift. *Note: unchecked optional detection is not yet implemented.* | Count + locations |
| 4.5 | **File organization** | Whether files follow a consistent internal structure (imports, types, extensions). *Not yet implemented.* | Pass/fail heuristic |

---

## 6. Scoring Model

### Category Weights (default, configurable via `.ai-friendly.yml`)

| Category | Weight | Check IDs (from `scoring.py`) |
|----------|--------|-------------------------------|
| **Discoverability** | 25% | `discoverability.claude_md` (1.1), `discoverability.doc_quartet` (2.1), `discoverability.readme` (3.4), `discoverability.ab_test_docs` (3.5) |
| **Readability** | 25% | `readability.file_size` (1.2), `readability.function_length` (1.3), `readability.complexity` (2.3), `readability.parameter_count` (2.6), `readability.nesting_depth` (3.6), `readability.dead_code` (4.2) |
| **Type Safety & Clarity** | 20% | `type_safety.type_annotations` (1.4), `type_safety.magic_values` (3.3), `type_safety.error_handling` (4.4), `type_safety.naming_descriptiveness` (2.4), `type_safety.naming_convention` (4.1), `type_safety.short_names` (2.4), `type_safety.force_unwrap` (4.4), `type_safety.empty_catch` (4.4) |
| **Documentation** | 15% | `documentation.docstring_coverage` (2.2) |
| **Testability** | 10% | `testability.test_presence` (2.5) |
| **Safety** | 5% | `safety.secrets` (1.5), `safety.pii` (1.6), `safety.dependency_pinning` (3.1), `safety.import_clarity` (3.2) |

### Per-Check Scoring

Each check produces a raw score from 0.0 (worst) to 1.0 (best):
- **Binary checks** (e.g., CLAUDE.md exists): 0.0 or 1.0
- **Ratio checks** (e.g., docstring coverage): the ratio itself (e.g., 73% = 0.73)
- **Threshold checks** (e.g., file length): 1.0 if under warning threshold, linear decay to 0.0 at critical threshold, 0.0 beyond

### Overall Score

```
category_score = weighted_average(check_scores within category)
overall_score  = sum(category_score_i * weight_i)  # yields 0–100
```

### Grade Mapping

| Score | Grade | Meaning |
|-------|-------|---------|
| 90-100 | A | Excellent -- AI can work effectively with minimal friction |
| 75-89 | B | Good -- minor improvements would help AI performance |
| 60-74 | C | Fair -- several areas need attention for reliable AI use |
| 40-59 | D | Poor -- significant barriers to AI comprehension |
| 0-39 | F | Critical -- AI will likely hallucinate or produce incorrect changes |

---

## 7. Report Format

### Human-Readable (Markdown)

```
# AI-Friendliness Report: Modules/TikTokIM

**Overall Score: 72/100 (Grade C)**
**Scanned: 2026-04-09 | Files: 342 | Languages: Swift (89%), ObjC (11%)**

## Category Scores
- Discoverability:     85/100  (CLAUDE.md present, missing workflow.md)
- Readability:         68/100  (12 files > 800 lines, 34 functions > 100 lines)
- Type Safety:         74/100  (91% typed signatures, 23 magic numbers)
- Documentation:       61/100  (docstring coverage: 61%)
- Testability:         55/100  (test files found for 55% of source files)
- Safety:             100/100  (no secrets detected)

## Top 5 Issues (by impact)
1. [CRITICAL] InboxDataController.swift:2,341 lines -- split into focused controllers
2. [HIGH] 34 functions exceed 100 lines -- extract helper methods
3. [HIGH] docs/workflow.md missing -- add data flow diagrams
4. [MEDIUM] 23 magic numbers across 8 files -- extract named constants
5. [MEDIUM] 45% of public APIs lack doc comments -- add /// documentation

## Delta from Baseline
+3 points overall (was 69). Improved: Discoverability (+10). Regressed: Readability (-2).
```

### Machine-Readable (JSON Schema)

```json
{
  "$schema": "ai-friendly-report/v1",
  "metadata": {
    "tool_version": "1.0.0",
    "timestamp": "2026-04-09T14:30:00Z",
    "target_path": "Modules/TikTokIM",
    "languages": {"swift": 0.89, "objc": 0.11},
    "file_count": 342
  },
  "scores": {
    "overall": 72,
    "grade": "C",
    "categories": {
      "discoverability": {"score": 85, "weight": 0.25},
      "readability": {"score": 68, "weight": 0.25},
      "type_safety": {"score": 74, "weight": 0.20},
      "documentation": {"score": 61, "weight": 0.15},
      "testability": {"score": 55, "weight": 0.10},
      "safety": {"score": 100, "weight": 0.05}
    }
  },
  "findings": [
    {
      "id": "readability.file_size",
      "severity": "critical",
      "file": "Classes/Core/Inbox/InboxDataController.swift",
      "line": null,
      "value": 2341,
      "threshold": 800,
      "message": "File exceeds 800 lines (2341 lines)",
      "suggestion": "Split into focused controllers by responsibility",
      "category": "readability"
    }
  ],
  "delta": {
    "baseline_date": "2026-04-02",
    "overall_change": +3,
    "category_changes": {"discoverability": +10, "readability": -2}
  }
}
```

---

## 8. Extensibility and Customization

### Configuration file: `.ai-friendly.yml`

```yaml
version: 1
weights:
  discoverability: 0.25
  readability: 0.25
  type_safety: 0.20
  documentation: 0.15
  testability: 0.10
  safety: 0.05

thresholds:
  file_lines_warning: 400
  file_lines_critical: 800
  function_lines_warning: 50
  function_lines_critical: 100
  complexity_warning: 10
  complexity_critical: 20
  parameter_count_warning: 5
  parameter_count_critical: 8
  nesting_depth_warning: 4
  nesting_depth_critical: 6

exclude:
  - "Vendors/**"
  - "**/*Generated*"
  - "**/Pods/**"

ab_test:
  enabled: true
  extra_patterns:                       # project-specific patterns added to built-ins
    - "MyCompanyExperiment\\("
    - "@MyFeatureFlag"

custom_checks:
  - id: "project.no_force_cast"
    pattern: "as!\\s"
    require_doc_comment: false
    severity: "warning"
    category: "type_safety"
    message: "Avoid force casting — use conditional cast (as?) with error handling"
```

### AB Test Detection

The AB Test Analyzer ships with built-in heuristic patterns that detect experiment and feature flag usage across common frameworks and naming conventions:

- **Generic APIs**: `abTest(`, `featureFlag(`, `experiment(`, `splitTest(`, `isFeatureEnabled(`, `getVariant(`, `getTreatment(`
- **Decorators/annotations**: `@ABTest`, `@FeatureFlag`, `@Experiment`, `@ABTestRegister`
- **Firebase Remote Config**: `remoteConfig.configValue(forKey:` calls
- **Optimizely**: `optimizely.activate(`, `optimizely.isFeatureEnabled(`, etc.
- **LaunchDarkly**: `ldClient.variation(` calls

All patterns match case-insensitive naming variants (camelCase, snake_case, PascalCase). Projects that use custom AB test frameworks can add additional regex patterns via `ab_test.extra_patterns` in `.ai-friendly.yml` — these are appended to the built-in list.

For each detected usage site, the analyzer checks whether a doc comment exists within the 3 preceding lines. Undocumented usages produce a `discoverability.ab_test_docs` finding of severity `warning`.

### Plugin Architecture

- Each analyzer implements a common `Analyzer` protocol/interface: `analyze(files, metadata, config) -> (findings, scores)`
- New analyzers can be added by dropping a conforming module into the analyzers directory
- Language-specific parsing is isolated behind a `LanguageParser` abstraction (Swift parser, ObjC parser, Python parser, etc.)
- Custom regex-based checks can be defined in `.ai-friendly.yml` without writing code

---

## 9. Integration Points

| Integration | Mechanism | Status | Description |
|-------------|-----------|--------|-------------|
| **CLI** | Python module | **Implemented** | `python3 -m ai_friendly <target> --format json` |
| **CI pipeline** | `--ci` flag + `--threshold` | **Implemented** | Exit non-zero if critical findings exist or score is below threshold |
| **Baseline tracking** | JSON file in repo | **Implemented** | `--baseline` flag computes delta against a previous report JSON |
| **make target** | Extend `makefile` | *Planned* | `make ai-friendly target=Modules/TikTokIM` -- follows existing `make lint` pattern |
| **Pre-commit hook** | Git hook | *Planned* | Run on changed files only; fail if any critical finding is new |
| **IDE (Cursor)** | MCP tool or Cursor rule | *Planned* | Expose as an MCP tool so AI assistants can self-check before proposing changes |
| **Zhongkui integration** | Adapt findings to Zhongkui rule format | *Planned* | Leverage existing `make lint` infrastructure for unified quality gates |

---

## 10. Security and Privacy Considerations

- **No network access**: The tool performs purely local, static analysis. It does not upload code, findings, or metadata to any external service.
- **Secret detection is one-way**: The tool reports the *presence and location* of suspected secrets but never includes the secret value itself in the report. Findings use masked representations (e.g., `"sk_live_****"`).
- **PII scanning**: Uses pattern matching (email, SSN regex) on string literals only. Does not attempt to classify user data semantically. Detected PII produces `warning`-level findings; values are never included in the report.
- **Report sensitivity**: The JSON report may contain file paths and line numbers that reveal internal architecture. Treat reports as internal/confidential if the source code is proprietary.
- **Exclude lists honored**: Files matching exclude patterns are never read or analyzed, preventing accidental scanning of vendored/third-party code with different security postures.
- **No code execution**: The tool never imports, compiles, or executes scanned code. All analysis is textual/AST-based.

---

## 11. Acceptance Criteria

### Functional

- Given a folder path, the tool produces both JSON and Markdown reports within 60 seconds for a module of up to 500 files
- Each of the 10 analyzers produces at least one finding or a clean pass
- The overall score is deterministic: same input always produces same score
- Delta comparison correctly identifies improvements and regressions vs. baseline
- Custom `.ai-friendly.yml` overrides are respected for weights, thresholds, and excludes

### Quality Gates (example thresholds for CI)

| Gate | Threshold | Action |
|------|-----------|--------|
| **Block merge** | Any new `critical` finding (secrets, 2000+ line file) | Pipeline fails |
| **Warn** | Overall score drops by > 5 points from baseline | Pipeline warns, does not block |
| **Informational** | Overall score < 60 | Comment on PR with report summary |

### Sample Pass/Fail

- **Pass**: Module with `CLAUDE.md`, all files under 500 lines, 80% docstring coverage, no secrets, tests present -> Score 88 (Grade B)
- **Fail**: Module with no `CLAUDE.md`, 5 files over 1000 lines, 20% docstring coverage, 3 hardcoded API keys -> Score 31 (Grade F), pipeline blocked on secrets

---

## Implementation Notes

- **Language**: Python 3.9+ with `PyYAML` as the only external dependency.
- **Parsing strategy (current)**: Regex/heuristic-based parsers for Swift and Objective-C (`SwiftParser`, `ObjCParser`). These extract function boundaries, parameter counts, return types, doc comments, nesting depth, and cyclomatic complexity without requiring Xcode or SourceKit. Other languages (Python, JS/TS, Java, Kotlin, Go, Rust, C/C++) are detected for file-level checks (size, naming, secrets) but do not yet have function-level parsers.
- **Parsing strategy (future)**: Migrate to `tree-sitter` grammars for multi-language AST access, which would give more reliable parsing and unlock function-level checks for all supported languages.
- **Phased rollout**: Priority 1-3 checks are fully implemented. Priority 4 checks 4.3 (logging quality) and 4.5 (file organization) are not yet implemented.
- **Leverage existing tools**: Consider integrating with TTKAnalyzer's complexity metrics (protobuf output) rather than reimplementing. Reuse Zhongkui rule format for CI compatibility.
