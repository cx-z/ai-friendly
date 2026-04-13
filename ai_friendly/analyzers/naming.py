"""Naming Analyzer: consistency, descriptiveness, convention violations."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, List, Tuple

from ..models import CheckScore, Finding, Severity
from .base import Analyzer, register_analyzer

if TYPE_CHECKING:
    from ..config import Config
    from ..models import FileInfo, ModuleMetadata

_IDENTIFIER = re.compile(r"\b([a-zA-Z_]\w*)\b")

_LOOP_VARS = {"i", "j", "k", "x", "y", "z", "n", "m", "_"}
_COMMON_SHORT = {"id", "ok", "io", "db", "ui", "vc", "vm", "ip", "os", "fn", "op", "rx", "tx"}
_SWIFT_KEYWORDS = {
    "if", "else", "for", "in", "while", "do", "switch", "case", "break",
    "continue", "return", "func", "var", "let", "class", "struct", "enum",
    "protocol", "import", "self", "super", "nil", "true", "false", "guard",
    "defer", "throw", "throws", "try", "catch", "as", "is", "where",
    "typealias", "static", "private", "public", "open", "internal",
    "fileprivate", "override", "mutating", "init", "deinit", "extension",
    "subscript", "lazy", "weak", "unowned", "final", "required",
    "convenience", "dynamic", "optional", "some", "any", "async", "await",
}
_OBJC_KEYWORDS = {
    "if", "else", "for", "while", "do", "switch", "case", "break",
    "continue", "return", "void", "int", "float", "double", "char",
    "long", "short", "unsigned", "signed", "const", "static", "extern",
    "typedef", "struct", "union", "enum", "sizeof", "NULL", "nil",
    "YES", "NO", "self", "super", "id", "Class", "SEL", "IMP",
    "BOOL", "NSObject", "NSString", "NSArray", "NSDictionary",
    "NSInteger", "NSUInteger", "CGFloat", "dispatch_async",
    "dispatch_once",
}
_ALL_KEYWORDS = _SWIFT_KEYWORDS | _OBJC_KEYWORDS

_CAMEL_CASE = re.compile(r"^[a-z][a-zA-Z0-9]*$")
_SNAKE_CASE = re.compile(r"^[a-z][a-z0-9_]*$")
_UPPER_CAMEL = re.compile(r"^[A-Z][a-zA-Z0-9]*$")


def _is_short_name(name: str) -> bool:
    return (
        len(name) <= 2
        and name not in _LOOP_VARS
        and name not in _COMMON_SHORT
        and name not in _ALL_KEYWORDS
        and not name.startswith("_")
    )


@register_analyzer
class NamingAnalyzer(Analyzer):
    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> Tuple[List[Finding], List[CheckScore]]:
        findings: List[Finding] = []
        short_names_total = 0
        total_identifiers = 0
        convention_violations = 0
        files_with_mixed = 0

        for fi in files:
            lines = fi.content.split("\n")
            short_names_in_file = 0
            camel_count = 0
            snake_count = 0

            for line in lines:
                stripped = line.strip()
                if stripped.startswith("//") or stripped.startswith("*") or stripped.startswith("///"):
                    continue
                if stripped.startswith("#") or stripped.startswith("@"):
                    continue

                for match in _IDENTIFIER.finditer(stripped):
                    name = match.group(1)
                    if name in _ALL_KEYWORDS:
                        continue
                    total_identifiers += 1

                    if _is_short_name(name):
                        short_names_in_file += 1

                    if _CAMEL_CASE.match(name) or _UPPER_CAMEL.match(name):
                        camel_count += 1
                    elif _SNAKE_CASE.match(name) and len(name) > 2:
                        snake_count += 1

            short_names_total += short_names_in_file
            if short_names_in_file > 5:
                findings.append(Finding(
                    check_id="type_safety.short_names",
                    severity=Severity.WARNING,
                    file=fi.relative_path,
                    line=None,
                    value=short_names_in_file,
                    threshold=5,
                    message=f"File has {short_names_in_file} very short variable names (<=2 chars)",
                    suggestion="Use descriptive names that reveal intent",
                    category="type_safety",
                ))

            if camel_count > 5 and snake_count > 5:
                ratio = min(camel_count, snake_count) / max(camel_count, snake_count)
                if ratio > 0.3:
                    files_with_mixed += 1
                    convention_violations += 1
                    findings.append(Finding(
                        check_id="type_safety.naming_convention",
                        severity=Severity.INFO,
                        file=fi.relative_path,
                        line=None,
                        value=f"camelCase:{camel_count} snake_case:{snake_count}",
                        threshold=None,
                        message=f"Mixed naming conventions: {camel_count} camelCase, {snake_count} snake_case",
                        suggestion="Adopt consistent naming convention per language",
                        category="type_safety",
                    ))

        naming_score = max(0.0, 1.0 - short_names_total * 0.005) if total_identifiers > 0 else 1.0
        convention_score = max(0.0, 1.0 - convention_violations * 0.1)

        scores = [
            CheckScore("type_safety.naming_descriptiveness", naming_score, "type_safety",
                        f"{short_names_total} short names found"),
            CheckScore("type_safety.naming_convention", convention_score, "type_safety",
                        f"{files_with_mixed} files with mixed conventions"),
        ]

        return findings, scores
