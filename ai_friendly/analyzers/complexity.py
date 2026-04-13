"""Complexity Analyzer: cyclomatic complexity, parameter count."""

from __future__ import annotations

from typing import TYPE_CHECKING, List, Tuple

from ..models import CheckScore, Finding, Severity
from ..parsers import get_parser
from .base import Analyzer, register_analyzer

if TYPE_CHECKING:
    from ..config import Config
    from ..models import FileInfo, ModuleMetadata


def _threshold_score(value: float, warn: float, crit: float) -> float:
    if value <= warn:
        return 1.0
    if value >= crit:
        return 0.0
    return 1.0 - (value - warn) / (crit - warn)


@register_analyzer
class ComplexityAnalyzer(Analyzer):
    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> Tuple[List[Finding], List[CheckScore]]:
        findings: List[Finding] = []
        complexity_scores: List[float] = []
        param_scores: List[float] = []

        warn_cc = config.thresholds["complexity_warning"]
        crit_cc = config.thresholds["complexity_critical"]
        warn_pc = config.thresholds["parameter_count_warning"]
        crit_pc = config.thresholds["parameter_count_critical"]

        for fi in files:
            parser = get_parser(fi.language)
            if not parser:
                continue

            functions = parser.extract_functions(fi)
            for fn in functions:
                cs = _threshold_score(fn.complexity, warn_cc, crit_cc)
                complexity_scores.append(cs)
                ps = _threshold_score(fn.parameter_count, warn_pc, crit_pc)
                param_scores.append(ps)

                if fn.complexity > crit_cc:
                    findings.append(Finding(
                        check_id="readability.complexity",
                        severity=Severity.CRITICAL,
                        file=fi.relative_path,
                        line=fn.start_line,
                        value=fn.complexity,
                        threshold=crit_cc,
                        message=f"Function '{fn.name}' has cyclomatic complexity {fn.complexity}",
                        suggestion="Decompose into smaller functions with single responsibility",
                        category="readability",
                    ))
                elif fn.complexity > warn_cc:
                    findings.append(Finding(
                        check_id="readability.complexity",
                        severity=Severity.WARNING,
                        file=fi.relative_path,
                        line=fn.start_line,
                        value=fn.complexity,
                        threshold=warn_cc,
                        message=f"Function '{fn.name}' has cyclomatic complexity {fn.complexity}",
                        suggestion="Consider simplifying branching logic",
                        category="readability",
                    ))

                if fn.parameter_count > crit_pc:
                    findings.append(Finding(
                        check_id="readability.parameter_count",
                        severity=Severity.CRITICAL,
                        file=fi.relative_path,
                        line=fn.start_line,
                        value=fn.parameter_count,
                        threshold=crit_pc,
                        message=f"Function '{fn.name}' has {fn.parameter_count} parameters",
                        suggestion="Group related parameters into a struct/config object",
                        category="readability",
                    ))
                elif fn.parameter_count > warn_pc:
                    findings.append(Finding(
                        check_id="readability.parameter_count",
                        severity=Severity.WARNING,
                        file=fi.relative_path,
                        line=fn.start_line,
                        value=fn.parameter_count,
                        threshold=warn_pc,
                        message=f"Function '{fn.name}' has {fn.parameter_count} parameters",
                        suggestion="Consider reducing parameter count",
                        category="readability",
                    ))

        avg_cc = sum(complexity_scores) / len(complexity_scores) if complexity_scores else 1.0
        avg_pc = sum(param_scores) / len(param_scores) if param_scores else 1.0

        scores = [
            CheckScore("readability.complexity", avg_cc, "readability",
                        f"Average complexity score: {avg_cc:.2f}"),
            CheckScore("readability.parameter_count", avg_pc, "readability",
                        f"Average parameter count score: {avg_pc:.2f}"),
        ]

        return findings, scores
