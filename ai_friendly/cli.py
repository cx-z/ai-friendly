"""CLI entry point for the AI-Friendliness Code Checker."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import List, Optional

from . import __version__
from .analyzers import ALL_ANALYZERS
from .baseline import compute_delta, load_baseline
from .config import load_config
from .discovery import collect_files, scan_module_metadata
from .models import CheckScore, Finding, Report
from .report import generate_json, generate_markdown
from .scoring import aggregate_scores


def run_analysis(
    target_path: str,
    languages: Optional[List[str]] = None,
    config_path: Optional[str] = None,
    baseline_path: Optional[str] = None,
    output_format: str = "both",
    output_dir: Optional[str] = None,
) -> Report:
    """Execute the full analysis pipeline and return a Report."""
    config = load_config(config_path)

    auto_config = os.path.join(target_path, ".ai-friendly.yml")
    if config_path is None and os.path.isfile(auto_config):
        config = load_config(auto_config)

    metadata = scan_module_metadata(target_path, config)
    files, lang_dist = collect_files(target_path, config, languages)

    all_findings: List[Finding] = []
    all_scores: List[CheckScore] = []

    for analyzer_cls in ALL_ANALYZERS:
        analyzer = analyzer_cls()
        findings, scores = analyzer.analyze(files, metadata, config)
        all_findings.extend(findings)
        all_scores.extend(scores)

    categories, overall, grade = aggregate_scores(all_scores, config)

    baseline_data = load_baseline(baseline_path) if baseline_path else None
    delta = compute_delta(overall, categories, baseline_data)

    rel_target = os.path.relpath(target_path) if not target_path.startswith("/") else target_path

    report = Report(
        tool_version=__version__,
        timestamp=datetime.now(timezone.utc).isoformat(),
        target_path=rel_target,
        languages=lang_dist,
        file_count=len(files),
        overall_score=overall,
        grade=grade,
        categories=categories,
        findings=all_findings,
        delta=delta,
    )

    _write_output(report, output_format, output_dir)

    return report


def _write_output(report: Report, fmt: str, output_dir: Optional[str]) -> None:
    if fmt in ("json", "both"):
        json_content = generate_json(report)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            path = os.path.join(output_dir, "ai-friendly-report.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write(json_content)
            print(f"JSON report written to {path}", file=sys.stderr)
        elif fmt == "json":
            print(json_content)

    if fmt in ("human", "both"):
        md_content = generate_markdown(report)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            path = os.path.join(output_dir, "ai-friendly-report.md")
            with open(path, "w", encoding="utf-8") as f:
                f.write(md_content)
            print(f"Markdown report written to {path}", file=sys.stderr)
        else:
            print(md_content)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="ai-friendly",
        description="Check whether code in a folder is AI-friendly.",
    )
    parser.add_argument(
        "target",
        help="Path to the folder to analyze",
    )
    parser.add_argument(
        "--languages",
        nargs="*",
        default=None,
        help="Languages to analyze (auto-detected if omitted)",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Path to .ai-friendly.yml config file",
    )
    parser.add_argument(
        "--baseline",
        default=None,
        help="Path to previous JSON report for delta comparison",
    )
    parser.add_argument(
        "--format",
        choices=["human", "json", "both"],
        default="both",
        help="Output format (default: both)",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Directory for report files (prints to stdout if omitted)",
    )
    parser.add_argument(
        "--ci",
        action="store_true",
        help="CI mode: exit with non-zero status if critical findings exist",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="Minimum passing score (CI mode: fail if below this)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    args = parser.parse_args()

    target = os.path.abspath(args.target)
    if not os.path.isdir(target):
        print(f"Error: '{args.target}' is not a valid directory", file=sys.stderr)
        sys.exit(1)

    start = time.monotonic()
    report = run_analysis(
        target_path=target,
        languages=args.languages,
        config_path=args.config,
        baseline_path=args.baseline,
        output_format=args.format,
        output_dir=args.output_dir,
    )
    elapsed = time.monotonic() - start

    print(f"\nCompleted in {elapsed:.1f}s | Score: {report.overall_score:.0f}/100 (Grade {report.grade.value})", file=sys.stderr)

    if args.ci:
        critical_count = sum(1 for f in report.findings if f.severity.value == "critical")
        if critical_count > 0:
            print(f"CI FAIL: {critical_count} critical finding(s)", file=sys.stderr)
            sys.exit(1)
        if args.threshold and report.overall_score < args.threshold:
            print(
                f"CI FAIL: score {report.overall_score:.0f} below threshold {args.threshold:.0f}",
                file=sys.stderr,
            )
            sys.exit(1)
        print("CI PASS", file=sys.stderr)


if __name__ == "__main__":
    main()
