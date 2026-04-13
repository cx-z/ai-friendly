"""Type Clarity Analyzer: type annotations, naming, magic values, error handling."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, List, Tuple

from ..models import CheckScore, Finding, Severity
from ..parsers import get_parser
from .base import Analyzer, register_analyzer

if TYPE_CHECKING:
    from ..config import Config
    from ..models import FileInfo, ModuleMetadata

_MAGIC_NUMBER = re.compile(
    r"(?<![.\w])"
    r"(?:(?:0x[\da-fA-F]{2,})|(?:[2-9]\d{0,})|(?:[1-9]\d{1,}))"
    r"(?:\.\d+)?"
    r"(?![.\w])"
)

_SAFE_MAGIC_CONTEXTS = re.compile(
    r"(?:case\s|enum\s|\.rawValue|version|Version|tag\s*=|Tag\s*=|priority|"
    r"#line|@objc|NSLayoutConstraint|UIColor|CGFloat|CGSize|CGRect|UIEdgeInsets|"
    r"cornerRadius|fontSize|font\(|\.font|\.alpha|\.width|\.height|"
    r"statusCode|httpStatus|errorCode|CGPoint)"
)


@register_analyzer
class TypeClarityAnalyzer(Analyzer):
    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> Tuple[List[Finding], List[CheckScore]]:
        findings: List[Finding] = []
        typed_count = 0
        total_count = 0
        magic_total = 0
        force_unwrap_total = 0
        empty_catch_total = 0

        for fi in files:
            parser = get_parser(fi.language)
            if not parser:
                continue

            functions = parser.extract_functions(fi)
            for fn in functions:
                if fn.is_public:
                    total_count += 1
                    if fn.has_return_type and fn.has_type_annotations:
                        typed_count += 1

            magic_count = 0
            for i, line in enumerate(fi.content.split("\n"), 1):
                stripped = line.strip()
                if stripped.startswith("//") or stripped.startswith("*") or stripped.startswith("///"):
                    continue
                if _SAFE_MAGIC_CONTEXTS.search(stripped):
                    continue
                matches = _MAGIC_NUMBER.findall(stripped)
                magic_count += len(matches)

            if magic_count > 5:
                findings.append(Finding(
                    check_id="type_safety.magic_values",
                    severity=Severity.WARNING,
                    file=fi.relative_path,
                    line=None,
                    value=magic_count,
                    threshold=5,
                    message=f"File contains {magic_count} potential magic numbers",
                    suggestion="Extract magic numbers into named constants",
                    category="type_safety",
                ))
            magic_total += magic_count

            if fi.language == "swift":
                fu = parser.has_force_unwraps(fi)
                force_unwrap_total += fu
                if fu > 3:
                    findings.append(Finding(
                        check_id="type_safety.force_unwrap",
                        severity=Severity.WARNING,
                        file=fi.relative_path,
                        line=None,
                        value=fu,
                        threshold=3,
                        message=f"File contains {fu} force unwraps",
                        suggestion="Use optional binding (if let/guard let) instead",
                        category="type_safety",
                    ))

            ec = parser.count_empty_catch_blocks(fi)
            empty_catch_total += ec
            if ec > 0:
                findings.append(Finding(
                    check_id="type_safety.empty_catch",
                    severity=Severity.WARNING,
                    file=fi.relative_path,
                    line=None,
                    value=ec,
                    threshold=0,
                    message=f"File contains {ec} empty catch block(s)",
                    suggestion="Handle or log errors in catch blocks",
                    category="type_safety",
                ))

        type_score = typed_count / total_count if total_count > 0 else 1.0
        magic_score = max(0.0, 1.0 - magic_total * 0.01)
        error_score = max(0.0, 1.0 - (force_unwrap_total + empty_catch_total) * 0.02)

        if total_count > 0 and type_score < 0.8:
            findings.append(Finding(
                check_id="type_safety.type_annotations",
                severity=Severity.WARNING,
                file=None,
                line=None,
                value=f"{type_score:.0%}",
                threshold=0.8,
                message=f"Only {type_score:.0%} of public functions have complete type annotations",
                suggestion="Add explicit return types and nullability annotations",
                category="type_safety",
            ))

        scores = [
            CheckScore("type_safety.type_annotations", type_score, "type_safety",
                        f"{typed_count}/{total_count} public functions fully typed"),
            CheckScore("type_safety.magic_values", magic_score, "type_safety",
                        f"{magic_total} magic numbers found"),
            CheckScore("type_safety.error_handling", error_score, "type_safety",
                        f"{force_unwrap_total} force unwraps, {empty_catch_total} empty catches"),
        ]

        return findings, scores
