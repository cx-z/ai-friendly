"""Custom Check Analyzer: user-defined regex checks from .ai-friendly.yml."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, List, Tuple

from ..models import CheckScore, Finding, Severity
from .base import Analyzer, register_analyzer

if TYPE_CHECKING:
    from ..config import Config, CustomCheck
    from ..models import FileInfo, ModuleMetadata

_SEVERITY_MAP = {
    "info": Severity.INFO,
    "warning": Severity.WARNING,
    "medium": Severity.WARNING,
    "critical": Severity.CRITICAL,
    "high": Severity.CRITICAL,
}


def _has_preceding_doc_comment(content: str, match_start: int) -> bool:
    """Check if there is a doc comment within 3 lines above the match."""
    prefix = content[:match_start]
    lines = prefix.split("\n")
    check_lines = lines[-4:] if len(lines) >= 4 else lines
    for line in check_lines:
        stripped = line.strip()
        if stripped.startswith("///") or stripped.startswith("/**") or stripped.startswith("* "):
            return True
        if stripped.startswith("#"):
            return True
    return False


def _process_check(
    check: "CustomCheck",
    files: List["FileInfo"],
) -> Tuple[List[Finding], int, int]:
    """Run a single custom check against all files, returning findings and counts."""
    findings: List[Finding] = []
    documented = 0
    total = 0

    try:
        compiled = re.compile(check.pattern)
    except re.error:
        return findings, 0, 0

    severity = _SEVERITY_MAP.get(check.severity, Severity.WARNING)
    category = check.category

    for fi in files:
        for match in compiled.finditer(fi.content):
            total += 1
            if check.require_doc_comment:
                if _has_preceding_doc_comment(fi.content, match.start()):
                    documented += 1
                    continue

            line_num = fi.content[: match.start()].count("\n") + 1
            findings.append(
                Finding(
                    check_id=check.id,
                    severity=severity,
                    file=fi.relative_path,
                    line=line_num,
                    value=match.group(0)[:50],
                    threshold=None,
                    message=check.message or f"Custom check '{check.id}' matched",
                    suggestion="Add documentation or address this pattern",
                    category=category,
                )
            )

    return findings, documented, total


@register_analyzer
class CustomCheckAnalyzer(Analyzer):
    """Runs user-defined custom checks from config.custom_checks.

    Each custom check specifies a regex pattern, an optional doc-comment
    requirement, severity, category, and message.  This keeps the tool
    generic — no business-specific patterns are hardcoded.
    """

    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> Tuple[List[Finding], List[CheckScore]]:
        if not config.custom_checks:
            return [], []

        all_findings: List[Finding] = []
        scores: List[CheckScore] = []

        for check in config.custom_checks:
            findings, documented, total = _process_check(check, files)
            all_findings.extend(findings)

            if check.require_doc_comment and total > 0:
                ratio = documented / total
                scores.append(
                    CheckScore(
                        check.id,
                        ratio,
                        check.category,
                        f"{documented}/{total} documented",
                    )
                )
            elif total > 0:
                scores.append(
                    CheckScore(
                        check.id,
                        0.0 if findings else 1.0,
                        check.category,
                        f"{total} occurrences found" if findings else "no issues",
                    )
                )

        return all_findings, scores
