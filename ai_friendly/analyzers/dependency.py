"""Dependency Analyzer: pinning, import clarity."""

from __future__ import annotations

import os
import re
from typing import TYPE_CHECKING, List, Tuple

from ..models import CheckScore, Finding, Severity
from .base import Analyzer, register_analyzer

if TYPE_CHECKING:
    from ..config import Config
    from ..models import FileInfo, ModuleMetadata

_PODSPEC_DEP = re.compile(r"\.dependency\s+['\"]([^'\"]+)['\"](?:\s*,\s*['\"]([^'\"]*)['\"])?")
_PODFILE_POD = re.compile(r"pod\s+['\"]([^'\"]+)['\"](?:\s*,\s*['\"]([^'\"]*)['\"])?")


@register_analyzer
class DependencyAnalyzer(Analyzer):
    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> Tuple[List[Finding], List[CheckScore]]:
        findings: List[Finding] = []
        unpinned_deps: List[str] = []
        total_deps = 0

        root = metadata.root_path
        for fname in os.listdir(root):
            fpath = os.path.join(root, fname)
            if not os.path.isfile(fpath):
                continue

            if fname.endswith(".podspec"):
                try:
                    with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                        content = f.read()
                except OSError:
                    continue
                for match in _PODSPEC_DEP.finditer(content):
                    dep_name = match.group(1)
                    version = match.group(2)
                    total_deps += 1
                    if not version or not version.strip():
                        unpinned_deps.append(dep_name)

            if fname.lower() in ("podfile", "podfile.lock"):
                try:
                    with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                        content = f.read()
                except OSError:
                    continue
                for match in _PODFILE_POD.finditer(content):
                    dep_name = match.group(1)
                    version = match.group(2)
                    total_deps += 1
                    if not version or not version.strip():
                        unpinned_deps.append(dep_name)

        if unpinned_deps:
            findings.append(Finding(
                check_id="safety.dependency_pinning",
                severity=Severity.WARNING,
                file=None,
                line=None,
                value=len(unpinned_deps),
                threshold=0,
                message=f"{len(unpinned_deps)} dependencies without version pinning: {', '.join(unpinned_deps[:5])}{'...' if len(unpinned_deps) > 5 else ''}",
                suggestion="Pin dependency versions for reproducible builds",
                category="safety",
            ))

        pin_score = 1.0
        if total_deps > 0:
            pin_score = (total_deps - len(unpinned_deps)) / total_deps

        import_issues = 0
        for fi in files:
            if fi.language == "swift":
                wildcard_imports = re.findall(r"import\s+\w+\s*\.\*", fi.content)
                import_issues += len(wildcard_imports)

        import_score = max(0.0, 1.0 - import_issues * 0.05)

        scores = [
            CheckScore("safety.dependency_pinning", pin_score, "safety",
                        f"{total_deps - len(unpinned_deps)}/{total_deps} dependencies pinned"),
            CheckScore("safety.import_clarity", import_score, "safety",
                        f"{import_issues} import clarity issues"),
        ]

        return findings, scores
