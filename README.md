# AI-Friendliness Code Checker

A static analysis tool that evaluates how effectively AI coding assistants (Cursor, Claude, Copilot, etc.) can understand, navigate, and safely modify code within a given folder. It produces a scored report with actionable improvement suggestions.

## Installation

Requires Python 3.9+.

```bash
# Install as a CLI tool (recommended)
pip install .

# Or install dependencies only (without CLI entry point)
pip install -r requirements.txt
```

The only external dependency is `pyyaml`.

## Quick Start

```bash
# If installed via pip install .
ai-friendly /path/to/your/code

# Or run as a module
python3 -m ai_friendly /path/to/your/code

# Human-readable Markdown report only
ai-friendly /path/to/your/code --format human

# JSON report only
ai-friendly /path/to/your/code --format json
```

## CLI Reference

```
usage: ai-friendly [-h] [--languages [LANG ...]] [--config PATH]
                   [--baseline PATH] [--format {human,json,both}]
                   [--output-dir DIR] [--ci] [--threshold SCORE]
                   [--max-score-drop DROP] [--version]
                   target
```

| Argument | Description |
|---|---|
| `target` | Path to the folder to analyze (required) |
| `--languages` | Languages to analyze, e.g. `swift objc python` (auto-detected if omitted) |
| `--config` | Path to `.ai-friendly.yml` config file |
| `--baseline` | Path to a previous JSON report for delta comparison |
| `--format` | Output format: `human`, `json`, or `both` (default: `both`) |
| `--output-dir` | Directory to write report files to (prints to stdout if omitted) |
| `--ci` | CI mode: exit non-zero if critical findings exist or score is below threshold |
| `--threshold` | Minimum passing score for CI mode (e.g. `60`) |
| `--max-score-drop` | Maximum allowed score drop from baseline in CI mode (e.g. `5`) |
| `--version` | Print version and exit |

## Usage Examples

```bash
# Save reports to a directory
python3 -m ai_friendly /path/to/module --format both --output-dir ./reports

# CI mode — exits non-zero on critical findings or score below 60
python3 -m ai_friendly /path/to/module --ci --threshold 60

# Compare against a previous run (delta reporting)
python3 -m ai_friendly /path/to/module --baseline ./reports/ai-friendly-report.json

# Use a custom config file
python3 -m ai_friendly /path/to/module --config .ai-friendly.yml

# Analyze only Swift and Objective-C files
python3 -m ai_friendly /path/to/module --languages swift objc
```

## Supported Languages

Languages are auto-detected by file extension. You can restrict analysis to specific languages with `--languages`.

| Language | Detection | Analysis Level |
|---|---|---|
| Swift, Objective-C | By extension | **Full** — file-level + function-level (length, complexity, parameters, nesting, docstrings, type annotations) |
| Python, JavaScript, TypeScript, Java, Kotlin, Ruby, Go, Rust, C, C++ | By extension | **File-level only** — file size, naming, magic values, secrets, dependencies (no function-level checks) |

Function-level checks (function length, parameter count, cyclomatic complexity, nesting depth, docstring coverage) require a language parser. Currently parsers exist for Swift and Objective-C. Contributions for other languages are welcome.

## What It Checks

The tool runs ten analyzers across six scoring categories:

### Scoring Categories (default weights)

| Category | Weight | What it measures |
|---|---|---|
| **Discoverability** | 25% | AI orientation docs (CLAUDE.md/AGENTS.md), doc quartet, README |
| **Readability** | 25% | File sizes, function lengths, complexity, nesting, dead code |
| **Type Safety & Clarity** | 20% | Type annotations, naming quality, magic values, error handling |
| **Documentation** | 15% | Docstring coverage on public APIs |
| **Testability** | 10% | Test file presence and source-to-test mapping |
| **Safety** | 5% | Hardcoded secrets, PII, dependency pinning, import clarity |

### Grading Scale

| Score | Grade | Meaning |
|---|---|---|
| 90–100 | A | Excellent — AI can work effectively with minimal friction |
| 75–89 | B | Good — minor improvements would help AI performance |
| 60–74 | C | Fair — several areas need attention for reliable AI use |
| 40–59 | D | Poor — significant barriers to AI comprehension |
| 0–39 | F | Critical — AI will likely hallucinate or produce incorrect changes |

## Configuration

The tool looks for `.ai-friendly.yml` in the target directory by default, or you can specify one with `--config`. All settings are optional — sensible defaults are built in.

```yaml
version: 1

# Category weights (must sum to 1.0)
weights:
  discoverability: 0.25
  readability: 0.25
  type_safety: 0.20
  documentation: 0.15
  testability: 0.10
  safety: 0.05

# Thresholds for size/complexity checks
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

# Glob patterns for files/directories to skip
exclude:
  - "Vendors/**"
  - "**/*Generated*"
  - "**/Pods/**"
  - "**/DerivedData/**"
  - "**/.build/**"

# AB test / feature flag detection (see below)
ab_test:
  enabled: true
  extra_patterns: []

# User-defined regex checks (see below)
custom_checks: []
```

### AB Test / Feature Flag Detection

The tool automatically detects AB test and feature flag usage using built-in heuristic patterns that cover common frameworks and naming conventions:

- Generic APIs: `abTest(`, `featureFlag(`, `experiment(`, `splitTest(`, `isFeatureEnabled(`, `getVariant(`, `getTreatment(`
- Decorators/annotations: `@ABTest`, `@FeatureFlag`, `@Experiment`, `@ABTestRegister`
- Firebase Remote Config, Optimizely, LaunchDarkly SDK calls

For each detected usage, the analyzer checks whether a doc comment exists nearby. Undocumented usages are reported as warnings under the **Discoverability** category.

If your project uses a custom AB test framework, add its patterns:

```yaml
ab_test:
  enabled: true
  extra_patterns:
    - "MyCompanyExperiment\\("
    - "@MyFeatureFlag"
```

Set `enabled: false` to disable AB test detection entirely.

### Custom Checks

You can define project-specific regex-based checks in the config file. Each custom check scans source files for a pattern and optionally requires a doc comment above each match.

```yaml
custom_checks:
  - id: "my_project.ab_test_docs"
    pattern: "@ABTestRegister\\s*\\("
    require_doc_comment: true
    severity: "warning"            # info | warning | medium | critical | high
    category: "discoverability"    # which scoring category this contributes to
    message: "AB test registration should have a doc comment explaining variants"

  - id: "my_project.no_force_cast"
    pattern: "as!\\s"
    require_doc_comment: false
    severity: "warning"
    category: "type_safety"
    message: "Avoid force casting — use conditional cast (as?) with error handling"
```

## CI Integration

Use `--ci` to enable quality gate evaluation. The tool exits with a non-zero status when:

1. Any **critical** finding exists (e.g. hardcoded secrets, extremely large files), or
2. The overall score falls below the `--threshold` value.

```bash
# In a CI pipeline
python3 -m ai_friendly ./src --ci --threshold 60 --format json --output-dir ./reports
```

Combine with `--baseline` to detect regressions:

```bash
python3 -m ai_friendly ./src \
  --ci --threshold 60 \
  --baseline ./reports/ai-friendly-report.json \
  --output-dir ./reports
```

## Output

### Markdown Report (stdout or `ai-friendly-report.md`)

```
# AI-Friendliness Report: src/my-module

**Overall Score: 72/100 (Grade C)**
**Scanned: 2026-04-09 | Files: 342 | Languages: Swift (89%), Objc (11%)**

## Category Scores
- Discoverability: 85/100  (CLAUDE.md present; 2/4 documentation files present)
- Readability: 68/100  (12 files exceed warning threshold)
- Type Safety & Clarity: 74/100
- Documentation: 61/100  (61% public APIs documented)
- Testability: 55/100
- Safety: 100/100
```

### JSON Report (stdout or `ai-friendly-report.json`)

Follows the `ai-friendly-report/v1` schema. Contains `metadata`, `scores` (overall + per-category), `findings` (with file, line, severity, suggestion), and optional `delta` from baseline.

## Project Structure

```
ai_friendly/
├── __init__.py          # Version constant
├── __main__.py          # python -m entry point
├── cli.py               # CLI argument parsing and orchestration
├── config.py            # .ai-friendly.yml loader
├── discovery.py         # File tree walking and language detection
├── models.py            # Data models (Finding, CheckScore, Report, etc.)
├── scoring.py           # Score aggregation and grade mapping
├── baseline.py          # Baseline comparison and delta computation
├── report.py            # JSON and Markdown report generators
├── ci.py                # CI quality gate evaluation
├── parsers/
│   ├── base.py          # LanguageParser interface
│   ├── swift_parser.py  # Swift function extraction
│   └── objc_parser.py   # Objective-C function extraction
└── analyzers/
    ├── base.py           # Analyzer interface
    ├── structure.py      # File size, function length, nesting, dead code
    ├── type_clarity.py   # Type annotations, magic values
    ├── documentation.py  # CLAUDE.md, doc quartet, docstrings, README
    ├── naming.py         # Naming conventions and descriptiveness
    ├── complexity.py     # Cyclomatic complexity
    ├── dependency.py     # Dependency pinning and import clarity
    ├── test_presence.py  # Test file mapping
    ├── safety.py         # Secrets and PII detection
    ├── ab_test.py        # AB test / feature flag detection
    └── ab_config.py      # User-defined custom checks
```
