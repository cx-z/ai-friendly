"""CI integration helpers: quality gate evaluation and PR comment generation."""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, Optional

from .models import Report, Severity


def evaluate_gates(
    report: Report,
    block_on_critical: bool = True,
    min_score: Optional[float] = None,
    max_score_drop: Optional[float] = None,
) -> tuple[bool, str]:
    """Evaluate CI quality gates.

    Returns (passed, message).
    """
    critical_count = sum(1 for f in report.findings if f.severity == Severity.CRITICAL)

    if block_on_critical and critical_count > 0:
        return False, f"BLOCKED: {critical_count} critical finding(s) detected"

    if min_score is not None and report.overall_score < min_score:
        return False, (
            f"BLOCKED: score {report.overall_score:.0f} is below "
            f"minimum threshold {min_score:.0f}"
        )

    if max_score_drop is not None and report.delta:
        if report.delta.overall_change < -max_score_drop:
            return False, (
                f"WARNING: score dropped by {abs(report.delta.overall_change):.0f} points "
                f"(max allowed: {max_score_drop:.0f})"
            )

    return True, f"PASSED: score {report.overall_score:.0f}/100 (Grade {report.grade.value})"


def generate_pr_comment(report: Report) -> str:
    """Generate a concise PR comment summarizing the report."""
    lines = []
    lines.append(f"## AI-Friendliness Check: {report.grade.value} ({report.overall_score:.0f}/100)")
    lines.append("")

    cat_labels = {
        "discoverability": "Discoverability",
        "readability": "Readability",
        "type_safety": "Type Safety",
        "documentation": "Documentation",
        "testability": "Testability",
        "safety": "Safety",
    }

    lines.append("| Category | Score |")
    lines.append("|----------|-------|")
    for name in ["discoverability", "readability", "type_safety", "documentation", "testability", "safety"]:
        cat = report.categories.get(name)
        if cat:
            label = cat_labels.get(name, name)
            lines.append(f"| {label} | {cat.score:.0f}/100 |")
    lines.append("")

    critical = [f for f in report.findings if f.severity == Severity.CRITICAL]
    if critical:
        lines.append(f"**{len(critical)} critical issue(s):**")
        for f in critical[:5]:
            loc = f.file or "module"
            lines.append(f"- `{loc}`: {f.message}")
        if len(critical) > 5:
            lines.append(f"- ...and {len(critical) - 5} more")
        lines.append("")

    if report.delta:
        sign = "+" if report.delta.overall_change >= 0 else ""
        lines.append(f"*Delta: {sign}{report.delta.overall_change:.0f} from baseline*")

    return "\n".join(lines)
