"""Test Presence Analyzer: test file mapping and coverage indicators."""

from __future__ import annotations

import os
import re
from typing import TYPE_CHECKING, Dict, List, Set, Tuple

from ..models import CheckScore, Finding, Severity
from .base import Analyzer, register_analyzer

if TYPE_CHECKING:
    from ..config import Config
    from ..models import FileInfo, ModuleMetadata

_TEST_FILE_PATTERNS = [
    re.compile(r"Test\.swift$"),
    re.compile(r"Tests\.swift$"),
    re.compile(r"Spec\.swift$"),
    re.compile(r"Tests?\.m$"),
    re.compile(r"Spec\.m$"),
    re.compile(r"test_.*\.py$"),
    re.compile(r".*_test\.py$"),
]


def _is_test_file(path: str) -> bool:
    basename = os.path.basename(path)
    return any(pat.search(basename) for pat in _TEST_FILE_PATTERNS)


def _source_name_for_test(test_path: str) -> str:
    """Derive the likely source file name from a test file name."""
    basename = os.path.basename(test_path)
    basename = re.sub(r"Tests?\.swift$", ".swift", basename)
    basename = re.sub(r"Spec\.swift$", ".swift", basename)
    basename = re.sub(r"Tests?\.m$", ".m", basename)
    basename = re.sub(r"Spec\.m$", ".m", basename)
    basename = re.sub(r"^test_", "", basename)
    basename = re.sub(r"_test\.py$", ".py", basename)
    return basename


@register_analyzer
class TestPresenceAnalyzer(Analyzer):
    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> Tuple[List[Finding], List[CheckScore]]:
        findings: List[Finding] = []

        source_files: List[str] = []
        test_files: List[str] = []

        for fi in files:
            if _is_test_file(fi.relative_path):
                test_files.append(fi.relative_path)
            else:
                source_files.append(fi.relative_path)

        test_source_names: Set[str] = set()
        for tf in test_files:
            test_source_names.add(_source_name_for_test(tf).lower())

        covered = 0
        for sf in source_files:
            basename = os.path.basename(sf).lower()
            if basename in test_source_names:
                covered += 1

        has_test_dir = len(metadata.test_directories) > 0
        has_test_files = len(test_files) > 0

        test_coverage = covered / len(source_files) if source_files else 1.0

        if not has_test_dir and not has_test_files:
            findings.append(Finding(
                check_id="testability.test_presence",
                severity=Severity.CRITICAL,
                file=None,
                line=None,
                value=0,
                threshold=None,
                message="No test files or test directories found",
                suggestion="Add unit tests to verify behavior and enable AI validation",
                category="testability",
            ))
        elif test_coverage < 0.3:
            findings.append(Finding(
                check_id="testability.test_presence",
                severity=Severity.WARNING,
                file=None,
                line=None,
                value=f"{test_coverage:.0%}",
                threshold=0.3,
                message=f"Low test coverage: {covered}/{len(source_files)} source files have corresponding tests ({test_coverage:.0%})",
                suggestion="Add tests for uncovered source files",
                category="testability",
            ))

        test_score = test_coverage
        if not has_test_dir and not has_test_files:
            test_score = 0.0

        scores = [
            CheckScore("testability.test_presence", test_score, "testability",
                        f"{covered}/{len(source_files)} source files have tests ({test_coverage:.0%})"),
        ]

        return findings, scores
