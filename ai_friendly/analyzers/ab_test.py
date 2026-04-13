"""AB Test Analyzer: detects AB test / feature flag usage and checks documentation.

Uses built-in heuristic patterns to identify AB test registrations, feature flag
lookups, and experiment APIs across common frameworks.  Projects can supply
additional patterns via the ``ab_test.extra_patterns`` config key.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, List, Set, Tuple

from ..models import CheckScore, Finding, Severity
from .base import Analyzer, register_analyzer

if TYPE_CHECKING:
    from ..config import Config
    from ..models import FileInfo, ModuleMetadata

# Built-in patterns covering common AB test / feature flag frameworks.
# Each pattern targets a *usage site* (function call, decorator, property access)
# rather than a definition, so that documentation is checked where the experiment
# is actually consumed.
_BUILTIN_PATTERNS: List[str] = [
    # Generic AB test / experiment APIs
    r"\b(?:ab_?test|abTest|ABTest|AbTest)\s*[(\.]",
    r"\b(?:experiment|Experiment)\s*[(\.]",
    r"\b(?:split_?test|splitTest|SplitTest)\s*[(\.]",
    # Feature flag / toggle APIs
    r"\b(?:feature_?flag|featureFlag|FeatureFlag)\s*[(\.]",
    r"\b(?:feature_?toggle|featureToggle|FeatureToggle)\s*[(\.]",
    r"\b(?:is_?feature_?enabled|isFeatureEnabled)\s*\(",
    # Treatment / variant retrieval
    r"\b(?:get_?variant|getVariant|get_?treatment|getTreatment)\s*\(",
    # Common decorators / annotations
    r"@(?:ABTest|FeatureFlag|Experiment|ABTestRegister)\b",
    # Firebase Remote Config
    r"remoteConfig\w*\s*\.\s*configValue\s*\(forKey\s*:",
    # Optimizely
    r"optimizely\s*\.\s*(?:activate|isFeatureEnabled|getFeatureVariable)\s*\(",
    # LaunchDarkly
    r"\bldClient\s*\.\s*\w*variation\s*\(",
    r"\bLDClient\.\w+\s*\.\s*\w*variation\s*\(",
]

_COMMENT_LINE = re.compile(r"^\s*(?://|/?\*|///|#\s|#!)")


def _has_doc_comment(content: str, match_start: int) -> bool:
    """Return True if a doc comment exists within 3 lines above *match_start*."""
    prefix = content[:match_start]
    lines = prefix.split("\n")
    check_lines = lines[-4:] if len(lines) >= 4 else lines
    for line in check_lines:
        stripped = line.strip()
        if stripped.startswith("///") or stripped.startswith("/**") or stripped.startswith("* "):
            return True
        if stripped.startswith('"""') or stripped.startswith("'''"):
            return True
        if stripped.startswith("# "):
            return True
    return False


@register_analyzer
class ABTestAnalyzer(Analyzer):
    """Detects AB test and feature flag usage across common frameworks
    and checks whether each usage site has documentation explaining the
    experiment, its variants, and expected behaviour.

    Built-in patterns cover generic naming conventions (``abTest``,
    ``featureFlag``, ``experiment``, …), popular SDKs (Firebase Remote
    Config, Optimizely, LaunchDarkly), and common decorator styles.
    Projects can extend detection with ``ab_test.extra_patterns`` in
    ``.ai-friendly.yml``.
    """

    def analyze(
        self,
        files: List["FileInfo"],
        metadata: "ModuleMetadata",
        config: "Config",
    ) -> Tuple[List[Finding], List[CheckScore]]:
        ab_cfg = config.ab_test
        if not ab_cfg.enabled:
            return [], []

        compiled: List[re.Pattern[str]] = []
        for raw in _BUILTIN_PATTERNS + ab_cfg.extra_patterns:
            try:
                compiled.append(re.compile(raw))
            except re.error:
                continue

        if not compiled:
            return [], []

        findings: List[Finding] = []
        documented = 0
        undocumented = 0

        for fi in files:
            lines = fi.content.split("\n")
            matched_lines: Set[int] = set()

            for pat in compiled:
                for m in pat.finditer(fi.content):
                    line_num = fi.content[: m.start()].count("\n") + 1
                    if line_num in matched_lines:
                        continue
                    matched_lines.add(line_num)

                    line_text = lines[line_num - 1] if line_num <= len(lines) else ""
                    if _COMMENT_LINE.match(line_text):
                        continue

                    if _has_doc_comment(fi.content, m.start()):
                        documented += 1
                    else:
                        undocumented += 1
                        findings.append(Finding(
                            check_id="discoverability.ab_test_docs",
                            severity=Severity.WARNING,
                            file=fi.relative_path,
                            line=line_num,
                            value=m.group(0).strip()[:60],
                            threshold=None,
                            message="AB test / feature flag usage without documentation",
                            suggestion=(
                                "Add a doc comment explaining the experiment, "
                                "its variants, and expected behavior"
                            ),
                            category="discoverability",
                        ))

        total = documented + undocumented
        score = documented / total if total > 0 else 1.0

        detail = (
            f"{documented}/{total} AB test usages documented"
            if total > 0
            else "No AB test usage detected"
        )
        scores = [
            CheckScore("discoverability.ab_test_docs", score, "discoverability", detail),
        ]

        return findings, scores
