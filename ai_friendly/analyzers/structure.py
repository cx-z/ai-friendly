"""Structure Analyzer: file sizes, function lengths, nesting depth, dead code."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, List, Tuple

from ..models import CheckScore, Finding, Severity
from ..parsers import get_parser
from .base import Analyzer, register_analyzer

if TYPE_CHECKING:
    from ..config import Config
    from ..models import FileInfo, ModuleMetadata

_COMMENTED_BLOCK = re.compile(
    r"(?:^[ \t]*//[^\n]*\n){5,}", re.MULTILINE
)


def _threshold_score(value: float, warn: float, crit: float) -> float:
    if value <= warn:
        return 1.0
    if value >= crit:
        return 0.0
    return 1.0 - (value - warn) / (crit - warn)


@register_analyzer
class StructureAnalyzer(Analyzer):
    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> Tuple[List[Finding], List[CheckScore]]:
        findings: List[Finding] = []
        file_scores: List[float] = []
        func_scores: List[float] = []
        nesting_scores: List[float] = []
        dead_code_count = 0

        warn_file = config.thresholds["file_lines_warning"]
        crit_file = config.thresholds["file_lines_critical"]
        warn_func = config.thresholds["function_lines_warning"]
        crit_func = config.thresholds["function_lines_critical"]
        warn_nest = config.thresholds.get("nesting_depth_warning", 4)
        crit_nest = config.thresholds.get("nesting_depth_critical", 6)

        for fi in files:
            score = _threshold_score(fi.line_count, warn_file, crit_file)
            file_scores.append(score)

            if fi.line_count > crit_file:
                findings.append(Finding(
                    check_id="readability.file_size",
                    severity=Severity.CRITICAL,
                    file=fi.relative_path,
                    line=None,
                    value=fi.line_count,
                    threshold=crit_file,
                    message=f"File exceeds {crit_file} lines ({fi.line_count} lines)",
                    suggestion="Split into focused files by responsibility",
                    category="readability",
                ))
            elif fi.line_count > warn_file:
                findings.append(Finding(
                    check_id="readability.file_size",
                    severity=Severity.WARNING,
                    file=fi.relative_path,
                    line=None,
                    value=fi.line_count,
                    threshold=warn_file,
                    message=f"File exceeds {warn_file} lines ({fi.line_count} lines)",
                    suggestion="Consider splitting into smaller files",
                    category="readability",
                ))

            parser = get_parser(fi.language)
            if parser:
                functions = parser.extract_functions(fi)
                for fn in functions:
                    fs = _threshold_score(fn.line_count, warn_func, crit_func)
                    func_scores.append(fs)
                    ns = _threshold_score(fn.max_nesting_depth, warn_nest, crit_nest)
                    nesting_scores.append(ns)

                    if fn.line_count > crit_func:
                        findings.append(Finding(
                            check_id="readability.function_length",
                            severity=Severity.CRITICAL,
                            file=fi.relative_path,
                            line=fn.start_line,
                            value=fn.line_count,
                            threshold=crit_func,
                            message=f"Function '{fn.name}' exceeds {crit_func} lines ({fn.line_count} lines)",
                            suggestion="Extract helper methods to reduce function size",
                            category="readability",
                        ))
                    elif fn.line_count > warn_func:
                        findings.append(Finding(
                            check_id="readability.function_length",
                            severity=Severity.WARNING,
                            file=fi.relative_path,
                            line=fn.start_line,
                            value=fn.line_count,
                            threshold=warn_func,
                            message=f"Function '{fn.name}' exceeds {warn_func} lines ({fn.line_count} lines)",
                            suggestion="Consider breaking into smaller methods",
                            category="readability",
                        ))

                    if fn.max_nesting_depth > crit_nest:
                        findings.append(Finding(
                            check_id="readability.nesting_depth",
                            severity=Severity.CRITICAL,
                            file=fi.relative_path,
                            line=fn.start_line,
                            value=fn.max_nesting_depth,
                            threshold=crit_nest,
                            message=f"Function '{fn.name}' has nesting depth {fn.max_nesting_depth}",
                            suggestion="Use early returns or extract nested logic",
                            category="readability",
                        ))
                    elif fn.max_nesting_depth > warn_nest:
                        findings.append(Finding(
                            check_id="readability.nesting_depth",
                            severity=Severity.WARNING,
                            file=fi.relative_path,
                            line=fn.start_line,
                            value=fn.max_nesting_depth,
                            threshold=warn_nest,
                            message=f"Function '{fn.name}' has nesting depth {fn.max_nesting_depth}",
                            suggestion="Reduce nesting with guard clauses or extraction",
                            category="readability",
                        ))

            blocks = _COMMENTED_BLOCK.findall(fi.content)
            dead_code_count += len(blocks)
            for block in blocks:
                line_num = fi.content[:fi.content.index(block)].count("\n") + 1
                findings.append(Finding(
                    check_id="readability.dead_code",
                    severity=Severity.INFO,
                    file=fi.relative_path,
                    line=line_num,
                    value=block.count("\n") + 1,
                    threshold=5,
                    message=f"Commented-out code block ({block.count(chr(10)) + 1} lines)",
                    suggestion="Remove dead code or move to documentation",
                    category="readability",
                ))

        avg_file = sum(file_scores) / len(file_scores) if file_scores else 1.0
        avg_func = sum(func_scores) / len(func_scores) if func_scores else 1.0
        avg_nest = sum(nesting_scores) / len(nesting_scores) if nesting_scores else 1.0
        dead_score = max(0.0, 1.0 - dead_code_count * 0.05)

        scores = [
            CheckScore("readability.file_size", avg_file, "readability",
                        f"{sum(1 for s in file_scores if s < 1.0)} files exceed warning threshold"),
            CheckScore("readability.function_length", avg_func, "readability",
                        f"{sum(1 for s in func_scores if s < 1.0)} functions exceed warning threshold"),
            CheckScore("readability.nesting_depth", avg_nest, "readability",
                        f"Average nesting score: {avg_nest:.2f}"),
            CheckScore("readability.dead_code", dead_score, "readability",
                        f"{dead_code_count} commented-out code blocks found"),
        ]

        return findings, scores
